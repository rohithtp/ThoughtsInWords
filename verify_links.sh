#!/usr/bin/env bash
set -euo pipefail

if [[ -d "${HOME:-}/.local/bin" && ":${PATH}:" != *":${HOME}/.local/bin:"* ]]; then
  export PATH="${HOME}/.local/bin:${PATH}"
fi

export PYTHONDONTWRITEBYTECODE=1
export UV_CACHE_DIR="${UV_CACHE_DIR:-/tmp/uv-cache}"
export UV_PYTHON_INSTALL_DIR="${UV_PYTHON_INSTALL_DIR:-/tmp/uv-python}"
export UV_TOOL_DIR="${UV_TOOL_DIR:-/tmp/uv-tools}"
export UV_PYTHON_PREFERENCE="${UV_PYTHON_PREFERENCE:-only-system}"

PYTHON_RUNNER=(python3 -B -)
if command -v uv >/dev/null 2>&1; then
  PYTHON_RUNNER=(uv run --no-project python3 -B -)
fi

"${PYTHON_RUNNER[@]}" <<'PY'
import glob
import os
import py_compile
import re
import subprocess
import sys
import tempfile
from datetime import datetime

errors = []

def strip_fenced_code(text: str) -> str:
    # Remove line-anchored backtick and tilde fenced code blocks so inline `~~~` spans never swallow headings
    cleaned = re.sub(
        r"^[ \t]*`{3,}[^\n]*\n.*?^[ \t]*`{3,}[ \t]*$",
        "",
        text,
        flags=re.MULTILINE | re.DOTALL,
    )
    return re.sub(
        r"^[ \t]*~{3,}[^\n]*\n.*?^[ \t]*~{3,}[ \t]*$",
        "",
        cleaned,
        flags=re.MULTILINE | re.DOTALL,
    )

def strip_code(text: str) -> str:
    # Remove fenced code blocks and inline code spans (supporting multi-backtick spans) so example snippets are ignored
    text = strip_fenced_code(text)
    text = re.sub(r"(`+)(?!`)(?:(?!\1)[^\n])+\1", "", text)
    return text

def extract_md_links(text: str):
    cleaned = strip_code(text)
    links = []
    for raw in re.findall(r"\[[^\]]*\]\(([^)]+)\)", cleaned):
        without_title = re.sub(r"""\s+(?:"[^"]*"|'[^']*')\s*$""", "", raw.strip())
        target = without_title.split("#", 1)[0].strip()
        if not target or target.startswith(("http://", "https://", "mailto:")):
            continue
        if target.endswith(".md"):
            links.append(target)
    return links

def extract_image_links(text: str):
    cleaned = strip_code(text)
    links = []
    for raw in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", cleaned):
        without_title = re.sub(r"""\s+(?:"[^"]*"|'[^']*')\s*$""", "", raw.strip())
        target = without_title.split("#", 1)[0].split("?", 1)[0].strip()
        if not target or target.startswith(("http://", "https://", "data:")):
            continue
        links.append(target)
    return links

def is_scratch_path(norm_path: str) -> bool:
    posix = norm_path.replace(os.sep, "/").lstrip("./")
    return posix == "scratch" or posix.startswith("scratch/")

# Discover all articles on disk
all_articles = sorted(
    f for f in glob.glob("articles/**/*.md", recursive=True)
    if f not in {"articles/README.md", "articles/CHANGELOG.md"}
)

# Check 1: Every relative .md link in articles/README.md resolves to an existing file in articles/
with open("articles/README.md", encoding="utf-8") as fh:
    readme_text = fh.read()

readme_links = extract_md_links(readme_text)
resolved_readme_targets = set()
broken_readme = []

for link in readme_links:
    full_path = os.path.normpath(os.path.join("articles", link))
    if is_scratch_path(full_path):
        errors.append(f"[Check 1] Published file articles/README.md must not link into unvalidated scratch/ zone: {link} -> {full_path}")
    elif not os.path.isfile(full_path):
        broken_readme.append((link, full_path))
    else:
        resolved_readme_targets.add(full_path)

if broken_readme:
    for link, full_path in broken_readme:
        errors.append(f"[Check 1] Broken link in articles/README.md: {link} -> {full_path}")
elif not any(e.startswith("[Check 1] ") for e in errors):
    print(f"✅ Check 1 passed: All {len(readme_links)} links in articles/README.md resolve to existing files.")

# Also verify relative .md links in root README.md and articles/CHANGELOG.md
if os.path.isfile("README.md"):
    with open("README.md", encoding="utf-8") as fh:
        root_links = extract_md_links(fh.read())
    for link in root_links:
        full_path = os.path.normpath(link)
        if is_scratch_path(full_path):
            errors.append(f"[Check 1b] Published file README.md must not link into unvalidated scratch/ zone: {link} -> {full_path}")
        elif not os.path.isfile(full_path):
            errors.append(f"[Check 1b] Broken link in README.md: {link} -> {full_path}")

if os.path.isfile("articles/CHANGELOG.md"):
    with open("articles/CHANGELOG.md", encoding="utf-8") as fh:
        changelog_links = extract_md_links(fh.read())
    for link in changelog_links:
        full_path = os.path.normpath(os.path.join("articles", link))
        if is_scratch_path(full_path):
            errors.append(f"[Check 1c] Published file articles/CHANGELOG.md must not link into unvalidated scratch/ zone: {link} -> {full_path}")
        elif not os.path.isfile(full_path):
            errors.append(f"[Check 1c] Broken link in articles/CHANGELOG.md: {link} -> {full_path}")

# Check 2: Every .md file under articles/ (excluding articles/README.md) is referenced in articles/README.md
unlisted = sorted(set(all_articles) - resolved_readme_targets)
if unlisted:
    for path in unlisted:
        errors.append(f"[Check 2] Unlisted article missing from articles/README.md: {path}")
else:
    print(f"✅ Check 2 passed: All {len(all_articles)} articles on disk are indexed in articles/README.md (0 orphans).")

# Check 3: Every relative .md link and local image embed inside every article resolves cleanly
# + Check 3b: Zero bare http(s) URLs (use Markdown [Title](url) for Jekyll/Kramdown clickable links)
# + Check 3c: Every same-page #anchor link resolves under both GFM and Jekyll/Kramdown slugs
def _norm_heading_slug_source(heading: str) -> str:
    norm = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", heading.strip())
    return re.sub(r"[`*_]", "", norm).strip()

def _gfm_slug(heading: str) -> str:
    return re.sub(r"\s", "-", re.sub(r"[^\w\s-]", "", heading.lower()))

def _kramdown_slug(heading: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"\s+", "-", re.sub(r"[^a-z0-9\s-]", "", heading.lower()))).strip("-")

broken_internal = []
bare_url_errors = []
anchor_errors = []
internal_link_count = 0
internal_image_count = 0
linked_articles = 0

for article in all_articles:
    with open(article, encoding="utf-8") as fh:
        content = fh.read()
    links = extract_md_links(content)
    if links:
        linked_articles += 1
    article_dir = os.path.dirname(article)
    for link in links:
        internal_link_count += 1
        target_path = os.path.normpath(os.path.join(article_dir, link))
        if is_scratch_path(target_path):
            broken_internal.append((article, link, f"{target_path} (unvalidated scratch/ zone)"))
        elif not os.path.isfile(target_path):
            broken_internal.append((article, link, target_path))
    for img_link in extract_image_links(content):
        internal_image_count += 1
        target_path = os.path.normpath(os.path.join(article_dir, img_link))
        if is_scratch_path(target_path):
            broken_internal.append((article, img_link, f"{target_path} (unvalidated scratch/ zone)"))
        elif not os.path.isfile(target_path):
            broken_internal.append((article, img_link, target_path))
    cleaned_no_code = strip_code(content)
    cleaned_no_refdefs = re.sub(r"^[ \t]*\[[^\]]+\]:\s*\S+.*$", "", cleaned_no_code, flags=re.MULTILINE)
    seen_bare = set()
    for m_url in re.finditer(r"""(?<![(\[<"'=])https?://[^\s)>]+""", cleaned_no_refdefs):
        bare_url = m_url.group(0).rstrip(".,;:")
        if bare_url not in seen_bare:
            seen_bare.add(bare_url)
            bare_url_errors.append((article, bare_url))
    norm_headings = [
        _norm_heading_slug_source(h)
        for h in re.findall(r"^#{1,6}\s+(.+?)\s*#*\s*$", cleaned_no_code, flags=re.MULTILINE)
    ]
    gfm_set = {_gfm_slug(h) for h in norm_headings}
    kr_set = {_kramdown_slug(h) for h in norm_headings}
    seen_anchors = set()
    for m_anch in re.finditer(r"\[[^\]]+\]\(#([^)]+)\)", cleaned_no_code):
        anchor = m_anch.group(1).strip()
        if not anchor or anchor in seen_anchors:
            continue
        in_gfm = anchor in gfm_set
        in_kr = anchor in kr_set
        if not in_gfm or not in_kr:
            seen_anchors.add(anchor)
            anchor_errors.append((article, anchor, in_gfm, in_kr))

if broken_internal:
    for article, link, target_path in broken_internal:
        errors.append(f"[Check 3] Broken internal link in {article}: {link} -> {target_path}")
if bare_url_errors:
    for article, bare_url in bare_url_errors:
        errors.append(
            f"[Check 3b] Bare URL in {article} (use Markdown [Title](url) so Jekyll/Kramdown renders a clickable link): {bare_url}"
        )
if anchor_errors:
    for article, anchor, in_gfm, in_kr in anchor_errors:
        errors.append(
            f"[Check 3c] Broken or GFM/Kramdown-mismatched #anchor in {article}: #{anchor} (GFM={in_gfm}, Kramdown={in_kr})"
        )
if not broken_internal and not bare_url_errors and not anchor_errors:
    print(
        f"✅ Check 3 passed: All {internal_link_count} internal cross-links across {linked_articles} articles "
        f"and {internal_image_count} local image embed(s) resolve cleanly (0 bare URLs, 0 broken/mismatched #anchors)."
    )

# Check 4: Zero empty directories under articles/ (and assets/), and 100% lowercase kebab-case naming
empty_dirs = []
for root, dirs, files in os.walk("articles"):
    if not dirs and not files:
        empty_dirs.append(root)

kebab_re = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*\.md$")
asset_kebab_re = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*\.(png|jpe?g|webp|svg|gif)$")
non_kebab = []
for article in all_articles:
    basename = os.path.basename(article)
    if not kebab_re.match(basename):
        non_kebab.append(article)

asset_errors = []
if os.path.isdir("assets"):
    for root, dirs, files in os.walk("assets"):
        if not dirs and not files:
            empty_dirs.append(root)
    if os.path.isdir("assets/images"):
        for root, _, files in os.walk("assets/images"):
            for fname in files:
                if fname.startswith("."):
                    continue
                rel_img = os.path.relpath(os.path.join(root, fname), "assets/images")
                parts = rel_img.split(os.sep)
                if len(parts) != 2 or not asset_kebab_re.match(fname):
                    asset_errors.append(os.path.join("assets/images", rel_img))

if empty_dirs:
    for d in empty_dirs:
        errors.append(f"[Check 4] Empty directory detected: {d}")
if non_kebab:
    for path in non_kebab:
        errors.append(f"[Check 4] Filename is not lowercase kebab-case.md: {path}")
if asset_errors:
    for path in asset_errors:
        errors.append(f"[Check 4] Image asset must be assets/images/<category>/<kebab-case>.<ext>: {path}")
if not empty_dirs and not non_kebab and not asset_errors:
    print(f"✅ Check 4 passed: 0 empty directories and 100% lowercase kebab-case compliance ({len(all_articles)} article files; assets/images layout valid).")

# Check 5: Hybrid Window [NEW] policy (7-day window from latest article date, min 3, max 5) & count parity
article_dates = {}
for article in all_articles:
    with open(article, encoding="utf-8") as fh:
        head = fh.read(1000)
    m = re.search(r"^\*\*Date:\*\*\s*([A-Za-z]+ \d{1,2}, \d{4})\s*$", head, flags=re.MULTILINE)
    if m:
        try:
            article_dates[article] = datetime.strptime(m.group(1).strip(), "%B %d, %Y").date()
        except ValueError:
            pass

cleaned_articles_readme = strip_fenced_code(readme_text)
articles_readme_new = {
    os.path.normpath(os.path.join("articles", match))
    for match in re.findall(
        r"^\s*-\s*\[[^\]]+\]\(([^)]+\.md)\)\s*\[NEW\]\s*$",
        cleaned_articles_readme,
        flags=re.MULTILINE,
    )
}

root_readme_text = ""
if os.path.isfile("README.md"):
    with open("README.md", encoding="utf-8") as fh:
        root_readme_text = fh.read()
cleaned_root_readme = strip_fenced_code(root_readme_text)
root_readme_new = {
    os.path.normpath(match)
    for match in re.findall(
        r"^\s*\*\s*\[[^\]]+\]\(([^)]+\.md)\).*\[NEW\]",
        cleaned_root_readme,
        flags=re.MULTILINE,
    )
}

check5_ok = True
if not article_dates:
    errors.append("[Check 5] No valid **Date:** headers found in articles/ to evaluate Hybrid Window.")
    check5_ok = False
else:
    latest_date = max(article_dates.values())
    within_7d = [f for f, dt in article_dates.items() if (latest_date - dt).days <= 7]
    expected_new_count = min(5, max(min(3, len(article_dates)), len(within_7d)))

    if articles_readme_new != root_readme_new:
        only_articles = sorted(articles_readme_new - root_readme_new)
        only_root = sorted(root_readme_new - articles_readme_new)
        if only_articles:
            errors.append(f"[Check 5] [NEW] entries in articles/README.md missing from README.md: {only_articles}")
        if only_root:
            errors.append(f"[Check 5] [NEW] entries in README.md missing from articles/README.md: {only_root}")
        check5_ok = False

    if len(articles_readme_new) != expected_new_count:
        errors.append(
            f"[Check 5] Expected {expected_new_count} [NEW] articles under Hybrid Window "
            f"(7d from {latest_date}: {len(within_7d)} within 7d, min 3, max 5), found {len(articles_readme_new)}."
        )
        check5_ok = False

    missing_dates = sorted(p for p in articles_readme_new if p not in article_dates)
    if missing_dates:
        errors.append(f"[Check 5] [NEW] articles missing valid **Date:** header: {missing_dates}")
        check5_ok = False
    elif articles_readme_new:
        selected_dates = [article_dates[p] for p in articles_readme_new]
        unselected_dates = [dt for p, dt in article_dates.items() if p not in articles_readme_new]
        if unselected_dates and min(selected_dates) < max(unselected_dates):
            errors.append(
                f"[Check 5] [NEW] selection skipped newer article(s): oldest selected is "
                f"{min(selected_dates)}, newest unselected is {max(unselected_dates)}."
            )
            check5_ok = False

cat_dir_match = re.search(r"## Category Directory \((\d+) Articles\)", readme_text)
if not cat_dir_match:
    errors.append("[Check 5] Missing '## Category Directory (<N> Articles)' header in articles/README.md.")
    check5_ok = False
elif int(cat_dir_match.group(1)) != len(all_articles):
    errors.append(
        f"[Check 5] Total count mismatch in articles/README.md Category Directory: "
        f"header says {cat_dir_match.group(1)}, disk has {len(all_articles)}."
    )
    check5_ok = False

root_count_match = re.search(r"Browse Full Article Index \((\d+) Articles\)", root_readme_text)
if not root_count_match:
    errors.append("[Check 5] Missing 'Browse Full Article Index (<N> Articles)' in README.md.")
    check5_ok = False
elif int(root_count_match.group(1)) != len(all_articles):
    errors.append(
        f"[Check 5] Total count mismatch in README.md: "
        f"header says {root_count_match.group(1)}, disk has {len(all_articles)}."
    )
    check5_ok = False

if check5_ok:
    print(
        f"✅ Check 5 passed: Hybrid Window [NEW] parity verified ({len(articles_readme_new)}/{expected_new_count} "
        f"within 7d of {latest_date}) and total count ({len(all_articles)}) synced across both READMEs."
    )

# Check 6: Article & Repo Revision Trail Parity (**Last Updated:**, ## Changelog, [UPDATED], articles/CHANGELOG.md)
check6_ok = True
if not os.path.isfile("articles/CHANGELOG.md"):
    errors.append("[Check 6] Missing repository-level activity log: articles/CHANGELOG.md.")
    check6_ok = False

updated_articles_meta = {}
has_changelog_section = set()

for article in all_articles:
    with open(article, encoding="utf-8") as fh:
        content = fh.read()
    head = content[:1000]
    lu_line = re.search(r"^\*\*Last Updated:\*\*(.*)$", head, flags=re.MULTILINE)
    if lu_line:
        lu_raw = lu_line.group(1).strip()
        try:
            lu_date = datetime.strptime(lu_raw, "%B %d, %Y").date()
        except ValueError:
            errors.append(f"[Check 6] Invalid **Last Updated:** format in {article}: {lu_raw!r} (expected 'Month Day, Year').")
            check6_ok = False
            continue

        updated_articles_meta[article] = lu_date
        if article not in article_dates:
            errors.append(f"[Check 6] {article} has **Last Updated:** but is missing a valid **Date:** header.")
            check6_ok = False
        elif lu_date < article_dates[article]:
            errors.append(
                f"[Check 6] {article} has **Last Updated:** ({lu_date}) earlier than **Date:** ({article_dates[article]})."
            )
            check6_ok = False

    cl_match = re.search(r"^## Changelog\s*$", content, flags=re.MULTILINE)
    if cl_match:
        cl_body = content[cl_match.end():]
        next_h2 = re.search(r"^##\s+", cl_body, flags=re.MULTILINE)
        if next_h2:
            cl_body = cl_body[:next_h2.start()]
        if re.search(r"^\s*[-*]\s+\*\*[^*]+:\*\*", cl_body, flags=re.MULTILINE):
            has_changelog_section.add(article)
        elif lu_line:
            errors.append(f"[Check 6] {article} has ## Changelog but no '- **Mon DD, YYYY:** ...' entry.")
            check6_ok = False
    elif lu_line:
        errors.append(f"[Check 6] {article} has **Last Updated:** but is missing a '## Changelog' section.")
        check6_ok = False

articles_readme_updated = {
    os.path.normpath(os.path.join("articles", match))
    for match in re.findall(
        r"^\s*-\s*\[[^\]]+\]\(([^)]+\.md)\)\s*\[UPDATED\]\s*$",
        cleaned_articles_readme,
        flags=re.MULTILINE,
    )
}
root_readme_updated = {
    os.path.normpath(match)
    for match in re.findall(
        r"^\s*\*\s*\[[^\]]+\]\(([^)]+\.md)\).*\[UPDATED\]",
        cleaned_root_readme,
        flags=re.MULTILINE,
    )
}

if articles_readme_updated != root_readme_updated:
    only_articles = sorted(articles_readme_updated - root_readme_updated)
    only_root = sorted(root_readme_updated - articles_readme_updated)
    if only_articles:
        errors.append(f"[Check 6] [UPDATED] entries in articles/README.md missing from README.md: {only_articles}")
    if only_root:
        errors.append(f"[Check 6] [UPDATED] entries in README.md missing from articles/README.md: {only_root}")
    check6_ok = False

if len(articles_readme_updated) > 5:
    errors.append(
        f"[Check 6] Expected at most 5 [UPDATED] articles in Recently Updated, found {len(articles_readme_updated)}."
    )
    check6_ok = False

both_badges = sorted((articles_readme_new & articles_readme_updated) | (root_readme_new & root_readme_updated))
if both_badges:
    errors.append(f"[Check 6] Article(s) cannot hold both [NEW] and [UPDATED] badges: {both_badges}")
    check6_ok = False

for article in sorted(articles_readme_updated):
    if article not in updated_articles_meta:
        errors.append(f"[Check 6] [UPDATED] article missing valid **Last Updated:** header: {article}")
        check6_ok = False
    if article not in has_changelog_section:
        errors.append(f"[Check 6] [UPDATED] article missing valid ## Changelog section: {article}")
        check6_ok = False

if check6_ok:
    print(
        f"✅ Check 6 passed: Revision trail verified ({len(updated_articles_meta)} updated article(s), "
        f"{len(articles_readme_updated)}/5 [UPDATED] badge(s) synced, articles/CHANGELOG.md present)."
    )

# Check 7: Review Reports Integrity, Bidirectional Article Links & 0-10 Scorecard Parity
check7_ok = True
all_reviews = sorted(
    f for f in glob.glob("reviews/**/*.md", recursive=True)
    if f != "reviews/README.md"
)

resolved_reviews_readme_targets = set()
if not os.path.isfile("reviews/README.md"):
    errors.append("[Check 7] Missing review reports index: reviews/README.md.")
    check7_ok = False
else:
    with open("reviews/README.md", encoding="utf-8") as fh:
        reviews_readme_text = fh.read()
    reviews_readme_links = extract_md_links(reviews_readme_text)
    for link in reviews_readme_links:
        full_path = os.path.normpath(os.path.join("reviews", link))
        if not os.path.isfile(full_path):
            errors.append(f"[Check 7] Broken link in reviews/README.md: {link} -> {full_path}")
            check7_ok = False
        else:
            resolved_reviews_readme_targets.add(full_path)

required_review_headings = [
    (r"^## 2\. Before vs\. After Scorecard \(0[–-]10\)\s*$", "## 2. Before vs. After Scorecard (0–10)"),
    (r"^## 3\. Reader Mode Review\s*$", "## 3. Reader Mode Review"),
    (r"^## 4\. Subject Matter Expert \(SME\) Review\s*$", "## 4. Subject Matter Expert (SME) Review"),
    (r"^## 5\. Technical Architect & Repo Concept Review\s*$", "## 5. Technical Architect & Repo Concept Review"),
]

required_v2_patterns = [
    (
        r"^\*\*Archetype:\*\*\s*`(?:systems-tooling|reflective-philosophical|practical-field-guide|comparative-licensing)`\s*$",
        "**Archetype:** `<archetype>`",
    ),
    (
        r"^\*\*Compliance Gate:\*\*\s*`(?:PASS|FAIL)`\s*$",
        "**Compliance Gate:** `<PASS|FAIL>`",
    ),
    (r"^## 1\. Executive Summary & Architectural Verdict\s*$", "## 1. Executive Summary & Architectural Verdict"),
    (r"^## 2\. Before vs\. After Scorecard \(0[–-]10\)\s*$", "## 2. Before vs. After Scorecard (0–10)"),
    (r"^## \d+\. Stage 3\.5: Voice, Concision & Anti-Bloat Audit\s*$", "## N. Stage 3.5: Voice, Concision & Anti-Bloat Audit"),
    (r"^## \d+\. Recommended Changes & Execution Log\s*$", "## N. Recommended Changes & Execution Log"),
]

v1_report_count = 0
v2_report_count = 0

for report in all_reviews:
    rel_report = os.path.relpath(report, "reviews")
    parts = rel_report.split(os.sep)
    basename = os.path.basename(report)

    # 1. Verify filename ends with -review.md and follows lowercase kebab-case.md
    if not kebab_re.match(basename) or not basename.endswith("-review.md") or len(parts) != 2:
        errors.append(
            f"[Check 7] Review report must be placed at reviews/<category>/<kebab-case>-review.md: {report}"
        )
        check7_ok = False
        continue

    category = parts[0]
    slug = basename[:-len("-review.md")]
    target_article = os.path.normpath(os.path.join("articles", category, f"{slug}.md"))

    with open(report, encoding="utf-8") as fh:
        report_text = fh.read()

    # 2. Verify every relative .md link inside the report resolves cleanly
    report_links = extract_md_links(report_text)
    report_dir = os.path.dirname(report)
    resolved_from_report = set()
    for link in report_links:
        target_path = os.path.normpath(os.path.join(report_dir, link))
        if not os.path.isfile(target_path):
            errors.append(f"[Check 7] Broken link in {report}: {link} -> {target_path}")
            check7_ok = False
        else:
            resolved_from_report.add(target_path)

    # 3. Verify corresponding target article exists on disk
    if not os.path.isfile(target_article):
        errors.append(f"[Check 7] Target article missing for review report {report}: expected {target_article}")
        check7_ok = False
    else:
        # 5. Verify bidirectional linking between report and target article
        if target_article not in resolved_from_report:
            errors.append(
                f"[Check 7] Review report {report} does not link back to target article ../../articles/{category}/{slug}.md"
            )
            check7_ok = False

        with open(target_article, encoding="utf-8") as fh:
            article_text = fh.read()
        article_links = extract_md_links(article_text)
        article_dir = os.path.dirname(target_article)
        resolved_from_article = {
            os.path.normpath(os.path.join(article_dir, link))
            for link in article_links
        }
        if report not in resolved_from_article:
            errors.append(
                f"[Check 7] Target article {target_article} does not link to review report ../../reviews/{category}/{slug}-review.md"
            )
            check7_ok = False

    # 4. Verify report is indexed in reviews/README.md
    if report not in resolved_reviews_readme_targets:
        errors.append(f"[Check 7] Review report missing from reviews/README.md index: {report}")
        check7_ok = False

    # 6. Verify required 0-10 scorecard and persona sections (Dual-Format Check 7: v1 legacy + v2 archetype)
    cleaned_report = strip_fenced_code(report_text)
    is_v2_report = bool(re.search(r"^\*\*Rubric Version:\*\*\s*v2\b", cleaned_report, flags=re.MULTILINE))
    if is_v2_report:
        v2_report_count += 1
        for pattern, label in required_v2_patterns:
            if not re.search(pattern, cleaned_report, flags=re.MULTILINE):
                errors.append(f"[Check 7] Rubric v2 review report {report} missing required field/section: {label}")
                check7_ok = False
        persona_sections = re.findall(r"^## [3-6]\. .+ Review\s*$", cleaned_report, flags=re.MULTILINE)
        if len(persona_sections) < 3:
            errors.append(
                f"[Check 7] Rubric v2 review report {report} must include at least 3 active persona Review sections (found {len(persona_sections)})."
            )
            check7_ok = False
    else:
        v1_report_count += 1
        for pattern, label in required_review_headings:
            if not re.search(pattern, cleaned_report, flags=re.MULTILINE):
                errors.append(f"[Check 7] Review report {report} missing required section: {label}")
                check7_ok = False

if check7_ok:
    print(
        f"✅ Check 7 passed: reviews/README.md valid and {len(all_reviews)} review report(s) verified "
        f"(v1={v1_report_count}, v2={v2_report_count}; bidirectional links & 0-10 scorecards intact)."
    )

# Check 8: Agent Skills Python Scripts, uv/pip Config, .gitignore & Control-Plane Integrity
check8_ok = True
for required_file in (
    "pyproject.toml",
    "requirements.txt",
    "pyrightconfig.json",
    ".agent/skills/organize_readme/scripts/run_python.sh",
    ".agent/skills/commit_and_push/scripts/prepare_commit.sh",
):
    if not os.path.isfile(required_file):
        errors.append(f"[Check 8] Missing required skill/Python configuration file: {required_file}")
        check8_ok = False

if not os.path.isfile(".gitignore"):
    errors.append("[Check 8] Missing .gitignore file.")
    check8_ok = False
else:
    gitignore_lines = {ln.strip() for ln in open(".gitignore", encoding="utf-8")}
    for pattern in ("__pycache__/", "*.py[codz]", ".venv/"):
        if pattern not in gitignore_lines:
            errors.append(f"[Check 8] .gitignore missing required Python ignore entry: {pattern}")
            check8_ok = False

skill_py_files = sorted(glob.glob(".agent/skills/**/*.py", recursive=True))
with tempfile.TemporaryDirectory() as pyc_tmp:
    for idx, py_file in enumerate(skill_py_files):
        try:
            py_compile.compile(py_file, cfile=os.path.join(pyc_tmp, f"mod_{idx}.pyc"), doraise=True)
        except py_compile.PyCompileError as exc:
            errors.append(f"[Check 8] Python compile failure in {py_file}: {exc}")
            check8_ok = False

skill_sh_files = sorted(glob.glob(".agent/skills/**/*.sh", recursive=True))
for sh_file in skill_sh_files:
    if not os.access(sh_file, os.X_OK):
        errors.append(f"[Check 8] Skill shell script is not executable: {sh_file}")
        check8_ok = False
    proc = subprocess.run(["bash", "-n", sh_file], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        errors.append(f"[Check 8] Bash syntax check failed for {sh_file} (exit {proc.returncode}): {detail}")
        check8_ok = False

no_pyc_env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
runner_sh = ".agent/skills/organize_readme/scripts/run_python.sh"
for test_script in (
    ".agent/skills/review_article/scripts/schemas.py",
    ".agent/skills/review_article/scripts/run_review_workflow.py",
    ".agent/skills/create_article/scripts/run_content_workflow.py",
    ".agent/skills/retire_article/scripts/run_retire_workflow.py",
    ".agent/skills/organize_readme/scripts/reconcile_indexes.py",
    ".agent/skills/organize_readme/scripts/manage_trails.py",
    ".agent/skills/revaluate_garden/scripts/scan_garden_drift.py",
    ".agent/skills/curate_ideas/scripts/manage_ideas.py",
    ".agent/skills/curate_ideas/scripts/run_curation_workflow.py",
    ".agent/skills/triage_articles/scripts/manage_triage.py",
    ".agent/skills/triage_articles/scripts/run_triage_workflow.py",
):
    if not os.path.isfile(test_script):
        errors.append(f"[Check 8] Missing required skill self-test script: {test_script}")
        check8_ok = False
        continue
    proc = subprocess.run(
        ["bash", runner_sh, test_script, "--self-test"],
        env=no_pyc_env,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        errors.append(f"[Check 8] Self-test failed for {test_script} (exit {proc.returncode}): {detail}")
        check8_ok = False

control_plane_docs = sorted(
    glob.glob(".agent/rules/**/*.md", recursive=True)
    + glob.glob(".agent/skills/**/*.md", recursive=True)
    + glob.glob("plan/**/*.md", recursive=True)
)
control_plane_links = 0
for doc in control_plane_docs:
    with open(doc, encoding="utf-8") as fh:
        cleaned_doc = strip_code(fh.read())
    doc_dir = os.path.dirname(doc)
    for raw in re.findall(r"\[[^\]]*\]\(([^)]+)\)", cleaned_doc):
        target = raw.split("#", 1)[0].strip()
        if not target or target.startswith(("http://", "https://", "mailto:")) or "<" in target:
            continue
        control_plane_links += 1
        resolved = os.path.normpath(os.path.join(doc_dir, target))
        if not os.path.exists(resolved):
            errors.append(f"[Check 8] Broken control-plane/plan link in {doc}: {target} -> {resolved}")
            check8_ok = False

if check8_ok:
    print(
        f"✅ Check 8 passed: uv/pip manifests & .gitignore valid, all {len(skill_py_files)} skill Python scripts "
        f"compiled & self-tested cleanly, all {len(skill_sh_files)} skill shell scripts passed bash -n, "
        f"and all {control_plane_links} control-plane/plan links resolve."
    )

# Check 9: Archive Integrity & Retirement Compliance (Invariant 5)
check9_ok = True
all_archived_articles = []
all_archived_reviews = []
if os.path.isdir("archive"):
    for root, dirs, files in os.walk("archive"):
        if not dirs and not files:
            errors.append(f"[Check 9] Empty directory under archive/: {root}")
            check9_ok = False

    all_archived_articles = sorted(
        f for f in glob.glob("archive/**/*.md", recursive=True)
        if f != "archive/README.md" and not f.startswith("archive/reviews/")
    )
    all_archived_reviews = sorted(glob.glob("archive/reviews/**/*.md", recursive=True))

    resolved_archive_readme_targets = set()
    if not os.path.isfile("archive/README.md"):
        errors.append("[Check 9] Missing archive ledger index: archive/README.md.")
        check9_ok = False
    else:
        with open("archive/README.md", encoding="utf-8") as fh:
            archive_readme_text = fh.read()
        for link in extract_md_links(archive_readme_text):
            full_path = os.path.normpath(os.path.join("archive", link))
            if not os.path.isfile(full_path):
                errors.append(f"[Check 9] Broken link in archive/README.md: {link} -> {full_path}")
                check9_ok = False
            else:
                resolved_archive_readme_targets.add(full_path)

    for arch_file in all_archived_articles:
        rel_arch = os.path.relpath(arch_file, "archive")
        parts = rel_arch.split(os.sep)
        basename = os.path.basename(arch_file)
        if len(parts) != 2 or not kebab_re.match(basename):
            errors.append(
                f"[Check 9] Archived article must be placed at archive/<category>/<kebab-case>.md: {arch_file}"
            )
            check9_ok = False
            continue

        active_duplicate = os.path.normpath(os.path.join("articles", parts[0], basename))
        if os.path.isfile(active_duplicate):
            errors.append(
                f"[Check 9] Duplicate active & archived article detected: {active_duplicate} and {arch_file}"
            )
            check9_ok = False

        if arch_file not in resolved_archive_readme_targets:
            errors.append(f"[Check 9] Archived article missing from archive/README.md index: {arch_file}")
            check9_ok = False

        with open(arch_file, encoding="utf-8") as fh:
            arch_text = fh.read()
        head = arch_text[:2500]

        date_m = re.search(r"^\*\*Date:\*\*\s*([A-Za-z]+ \d{1,2}, \d{4})\s*$", head, flags=re.MULTILINE)
        if not date_m:
            errors.append(f"[Check 9] Archived article missing valid **Date:** header: {arch_file}")
            check9_ok = False

        status_m = re.search(
            r"^\*\*Status:\*\*\s*(Retired \((?:Superseded|Archived)\))\s*$",
            head,
            flags=re.MULTILINE,
        )
        if not status_m:
            errors.append(
                f"[Check 9] Archived article missing '**Status:** Retired (Superseded|Archived)': {arch_file}"
            )
            check9_ok = False

        retired_m = re.search(r"^\*\*Retired:\*\*\s*([A-Za-z]+ \d{1,2}, \d{4})\s*$", head, flags=re.MULTILINE)
        if not retired_m:
            errors.append(f"[Check 9] Archived article missing valid **Retired:** header: {arch_file}")
            check9_ok = False

        if status_m and status_m.group(1) == "Retired (Superseded)":
            sup_m = re.search(
                r"^\*\*Superseded By:\*\*\s*\[[^\]]+\]\(([^)]+\.md)\)\s*$",
                head,
                flags=re.MULTILINE,
            )
            if not sup_m:
                errors.append(
                    f"[Check 9] Superseded archived article missing '**Superseded By:**' link: {arch_file}"
                )
                check9_ok = False

        if not re.search(r"^>\s*\*\*Archived:\*\*\s+.+$", head, flags=re.MULTILINE):
            errors.append(f"[Check 9] Archived article missing '> **Archived:** ...' callout: {arch_file}")
            check9_ok = False

        if not re.search(r"^## Changelog\s*$", strip_code(arch_text), flags=re.MULTILINE):
            errors.append(f"[Check 9] Archived article missing '## Changelog' section: {arch_file}")
            check9_ok = False

        arch_dir = os.path.dirname(arch_file)
        for link in extract_md_links(arch_text):
            target_path = os.path.normpath(os.path.join(arch_dir, link))
            if not os.path.isfile(target_path):
                errors.append(f"[Check 9] Broken internal link in {arch_file}: {link} -> {target_path}")
                check9_ok = False
        for img_link in extract_image_links(arch_text):
            target_path = os.path.normpath(os.path.join(arch_dir, img_link))
            if not os.path.isfile(target_path):
                errors.append(f"[Check 9] Broken local image link in {arch_file}: {img_link} -> {target_path}")
                check9_ok = False

    for arch_rev in all_archived_reviews:
        with open(arch_rev, encoding="utf-8") as fh:
            rev_text = fh.read()
        rev_dir = os.path.dirname(arch_rev)
        for link in extract_md_links(rev_text):
            target_path = os.path.normpath(os.path.join(rev_dir, link))
            if not os.path.isfile(target_path):
                errors.append(f"[Check 9] Broken link in archived review {arch_rev}: {link} -> {target_path}")
                check9_ok = False

    if check9_ok:
        print(
            f"✅ Check 9 passed: archive/README.md valid and {len(all_archived_articles)} archived article(s) "
            f"(+{len(all_archived_reviews)} archived review(s)) verified cleanly."
        )
else:
    print("✅ Check 9 passed: No archived articles present (archive/ not yet initialized).")

# Check 10: Idea Backlog Integrity (ideas/backlog.json, ideas/README.md, ideas/briefs/)
total_ideas = 0
if os.path.isdir("ideas"):
    import json
    from pathlib import Path

    curate_scripts = os.path.abspath(".agent/skills/curate_ideas/scripts")
    if curate_scripts not in sys.path:
        sys.path.insert(0, curate_scripts)
    from manage_ideas import verify_backlog_integrity

    check10_errors = verify_backlog_integrity(Path("."))
    if check10_errors:
        errors.extend(check10_errors)
    else:
        with open("ideas/backlog.json", encoding="utf-8") as fh:
            backlog_data = json.load(fh)
        ideas_list = backlog_data.get("ideas", [])
        total_ideas = len(ideas_list)
        ready_ideas = sum(1 for item in ideas_list if item.get("status") == "ready")
        published_ideas = sum(1 for item in ideas_list if item.get("status") == "published")
        print(
            f"✅ Check 10 passed: ideas/backlog.json schema-valid, ideas/README.md deterministically synced "
            f"({total_ideas} ideas: {ready_ideas} ready, {published_ideas} published), 0 slug collisions & 0 broken links."
        )
else:
    print("✅ Check 10 passed: No idea backlog present (ideas/ not yet initialized).")

# Check 11: Article Lifecycle Triage Queue Integrity (triage/queue.json, triage/README.md)
total_triage = 0
if os.path.isdir("triage"):
    import json as _triage_json
    from pathlib import Path as _TriagePath

    triage_scripts = os.path.abspath(".agent/skills/triage_articles/scripts")
    if triage_scripts not in sys.path:
        sys.path.insert(0, triage_scripts)
    from manage_triage import verify_triage_integrity

    check11_errors = verify_triage_integrity(_TriagePath("."))
    if check11_errors:
        errors.extend(check11_errors)
    else:
        with open("triage/queue.json", encoding="utf-8") as fh:
            triage_data = _triage_json.load(fh)
        triage_items = triage_data.get("items", [])
        total_triage = len(triage_items)
        queued_triage = sum(1 for it in triage_items if it.get("status") == "queued")
        in_prog_triage = sum(1 for it in triage_items if it.get("status") == "in_progress")
        resolved_triage = sum(1 for it in triage_items if it.get("status") == "resolved")
        exempt_triage = sum(1 for it in triage_items if it.get("status") == "exempt")
        print(
            f"✅ Check 11 passed: triage/queue.json schema-valid, triage/README.md deterministically synced "
            f"({total_triage} items: {queued_triage} queued, {in_prog_triage} in_progress, "
            f"{resolved_triage} resolved, {exempt_triage} exempt) & 0 broken links."
        )
else:
    print("✅ Check 11 passed: No triage ledger present (triage/ not yet initialized).")

# Check 12: Jekyll / GitHub Pages Liquid Syntax Safety & Tier 0 Mermaid Hygiene/Pin Gate (12b)
liquid_checked_files = 0
liquid_check_ok = True
mermaid_blocks_checked = 0
mermaid_check_ok = True
mermaid_pin = "none"
liquid_skip_dirs = {"scratch", "node_modules", "__pycache__", "build", "dist", "venv", "env"}
liquid_token_re = re.compile(r"\{%-?\s*(raw|endraw)\s*-?%\}|\{%|\{\{")
mermaid_fence_re = re.compile(
    r"^[ \t]*`{3,}mermaid[ \t]*\n(.*?)^[ \t]*`{3,}[ \t]*$",
    re.MULTILINE | re.DOTALL,
)
mermaid_keywords = {
    "flowchart",
    "graph",
    "sequenceDiagram",
    "stateDiagram",
    "stateDiagram-v2",
    "classDiagram",
    "classDiagram-v2",
    "erDiagram",
    "journey",
    "gantt",
    "pie",
    "mindmap",
    "timeline",
    "quadrantChart",
    "xychart-beta",
    "gitGraph",
    "C4Context",
    "C4Container",
    "C4Component",
    "C4Dynamic",
    "C4Deployment",
    "sankey-beta",
    "block-beta",
    "packet-beta",
    "kanban",
    "architecture-beta",
    "requirementDiagram",
    "zenuml",
    "radar-beta",
    "treemap-beta",
    "venn-beta",
    "ishikawa",
}

for root, dirs, files in os.walk("."):
    dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in liquid_skip_dirs)
    for fname in sorted(files):
        if not fname.endswith(".md") or fname.startswith("."):
            continue
        rel_path = os.path.normpath(os.path.join(root, fname)).replace("\\", "/")
        liquid_checked_files += 1
        with open(rel_path, encoding="utf-8") as fh:
            raw_text = fh.read()

        in_raw = False
        raw_open_line = 0
        for m in liquid_token_re.finditer(raw_text):
            line_no = raw_text.count("\n", 0, m.start()) + 1
            tag_kind = m.group(1)
            if tag_kind == "raw":
                if in_raw:
                    errors.append(
                        f"[Check 12] Nested Liquid raw tag in {rel_path}:{line_no} "
                        f"(already opened at line {raw_open_line})."
                    )
                    liquid_check_ok = False
                else:
                    in_raw = True
                    raw_open_line = line_no
            elif tag_kind == "endraw":
                if not in_raw:
                    errors.append(
                        f"[Check 12] Unmatched Liquid endraw tag in {rel_path}:{line_no}."
                    )
                    liquid_check_ok = False
                else:
                    in_raw = False
                    raw_open_line = 0
            else:
                if not in_raw:
                    line_end = raw_text.find("\n", m.start())
                    if line_end == -1:
                        line_end = len(raw_text)
                    snippet = raw_text[m.start():min(line_end, m.start() + 60)].strip()
                    errors.append(
                        f"[Check 12] Unguarded Liquid delimiter in {rel_path}:{line_no}: {snippet!r} "
                        f"— wrap in <!-- {{% raw %}} --> ... <!-- {{% endraw %}} --> for Jekyll / GitHub Pages safety."
                    )
                    liquid_check_ok = False
        if in_raw:
            errors.append(
                f"[Check 12] Unclosed Liquid raw tag in {rel_path} (opened at line {raw_open_line})."
            )
            liquid_check_ok = False

        # Check 12b: Tier 0 static Mermaid fenced-block hygiene
        for mm in mermaid_fence_re.finditer(raw_text):
            mermaid_blocks_checked += 1
            block_line = raw_text.count("\n", 0, mm.start()) + 1
            non_comment = [
                ln.strip()
                for ln in mm.group(1).splitlines()
                if ln.strip() and not ln.strip().startswith("%%")
            ]
            if not non_comment:
                errors.append(
                    f"[Check 12b] Empty mermaid fenced block in {rel_path}:{block_line}."
                )
                mermaid_check_ok = False
                continue
            header_token = non_comment[0].split()[0].rstrip(":{")
            if header_token not in mermaid_keywords:
                errors.append(
                    f"[Check 12b] Unrecognized Mermaid diagram header {header_token!r} in {rel_path}:{block_line}."
                )
                mermaid_check_ok = False

# Check 12b: GitHub Pages Mermaid wiring & exact-semver pin validation
head_custom_path = "_includes/head-custom.html"
mermaid_js_path = "assets/js/mermaid-init.js"
mermaid_css_path = "assets/css/mermaid.css"
if os.path.isfile(head_custom_path) or os.path.isfile(mermaid_js_path):
    for req_asset in (head_custom_path, mermaid_js_path, mermaid_css_path):
        if not os.path.isfile(req_asset):
            errors.append(f"[Check 12b] Missing required GitHub Pages Mermaid asset: {req_asset}")
            mermaid_check_ok = False
    if os.path.isfile(head_custom_path):
        with open(head_custom_path, encoding="utf-8") as fh:
            head_html = fh.read()
        for expected_ref in ("/assets/css/mermaid.css", "/assets/js/mermaid-init.js", "relative_url"):
            if expected_ref not in head_html:
                errors.append(
                    f"[Check 12b] {head_custom_path} missing expected reference/filter: {expected_ref!r}"
                )
                mermaid_check_ok = False
    if os.path.isfile(mermaid_js_path):
        with open(mermaid_js_path, encoding="utf-8") as fh:
            mermaid_js = fh.read()
        pin_match = re.search(r"""MERMAID_MODULE_URL\s*=\s*["']([^"']+)["']""", mermaid_js)
        if not pin_match:
            errors.append(f"[Check 12b] {mermaid_js_path} missing MERMAID_MODULE_URL constant.")
            mermaid_check_ok = False
        else:
            mod_url = pin_match.group(1).strip()
            cdn_pin_match = re.match(
                r"^https://[^\s]+/mermaid@(\d+\.\d+\.\d+)/dist/mermaid\.esm\.min\.mjs$",
                mod_url,
            )
            if cdn_pin_match:
                mermaid_pin = f"mermaid@{cdn_pin_match.group(1)}"
            else:
                local_rel = mod_url.lstrip("./").lstrip("/")
                if local_rel.startswith("assets/vendor/") and os.path.isfile(local_rel):
                    mermaid_pin = "local-vendored"
                else:
                    errors.append(
                        f"[Check 12b] MERMAID_MODULE_URL in {mermaid_js_path} must be pinned to an exact "
                        f"semver CDN ESM URL (mermaid@X.Y.Z/dist/mermaid.esm.min.mjs) or an existing file "
                        f"under assets/vendor/: got {mod_url!r}."
                    )
                    mermaid_check_ok = False

if liquid_check_ok and mermaid_check_ok:
    print(
        f"✅ Check 12 passed: Jekyll / GitHub Pages Liquid safety verified across "
        f"{liquid_checked_files} Markdown file(s) (0 unguarded/unbalanced Liquid tags) & "
        f"Mermaid hygiene passed ({mermaid_blocks_checked} diagram(s), pin: {mermaid_pin})."
    )

# Check 13: Arc & Cross-Cutting Reading Trail Topology Integrity (articles/trails.json)
total_arcs = 0
total_trails = 0
if os.path.isfile("articles/trails.json"):
    from pathlib import Path as _TrailsPath

    trails_scripts = os.path.abspath(".agent/skills/organize_readme/scripts")
    if trails_scripts not in sys.path:
        sys.path.insert(0, trails_scripts)
    from manage_trails import load_manifest as _load_trails_manifest, verify_trails_integrity

    check13_errors = verify_trails_integrity(_TrailsPath("."))
    if check13_errors:
        errors.extend(check13_errors)
    else:
        trails_data = _load_trails_manifest(_TrailsPath("."))
        total_arcs = len(trails_data.get("arcs", []))
        total_trails = len(trails_data.get("trails", []))
        print(
            f"✅ Check 13 passed: articles/trails.json schema-valid and synced with articles/README.md "
            f"({total_arcs} arcs, {total_trails} reading trails)."
        )
else:
    print("✅ Check 13 passed: No trails manifest present (articles/trails.json not yet initialized).")

# Check 14: Companion Utilities Integrity (utils/)
total_utils = 0
if os.path.isdir("utils"):
    import json as _utils_json

    check14_ok = True
    kebab_dir_re = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

    def extract_local_links(text: str):
        cleaned = strip_code(text)
        links = []
        for raw in re.findall(r"\[[^\]]*\]\(([^)]+)\)", cleaned):
            without_title = re.sub(r"""\s+(?:"[^"]*"|'[^']*')\s*$""", "", raw.strip())
            target = without_title.split("#", 1)[0].split("?", 1)[0].strip()
            if not target or target.startswith(("http://", "https://", "mailto:", "data:")) or "<" in target:
                continue
            links.append(target)
        return links

    for root, dirs, files in os.walk("utils"):
        if not dirs and not files:
            errors.append(f"[Check 14] Empty directory detected under utils/: {root}")
            check14_ok = False

    resolved_utils_readmes = set()
    utils_readme_path = "utils/README.md"
    if not os.path.isfile(utils_readme_path):
        errors.append("[Check 14] Missing companion utilities index: utils/README.md.")
        check14_ok = False
    else:
        with open(utils_readme_path, encoding="utf-8") as fh:
            utils_readme_text = fh.read()
        for link in extract_local_links(utils_readme_text):
            resolved = os.path.normpath(os.path.join("utils", link))
            if is_scratch_path(resolved):
                errors.append(f"[Check 14] Published file utils/README.md must not link into scratch/: {link} -> {resolved}")
                check14_ok = False
            elif not os.path.exists(resolved):
                errors.append(f"[Check 14] Broken local link in utils/README.md: {link} -> {resolved}")
                check14_ok = False
            else:
                resolved_utils_readmes.add(resolved)

    util_dirs = sorted(
        d for d in os.listdir("utils")
        if os.path.isdir(os.path.join("utils", d)) and not d.startswith(".")
    )
    total_utils = len(util_dirs)
    for slug in util_dirs:
        util_dir = os.path.join("utils", slug)
        if not kebab_dir_re.match(slug):
            errors.append(f"[Check 14] Utility directory name must be lowercase kebab-case: {util_dir}")
            check14_ok = False
        slug_readme = os.path.join(util_dir, "README.md")
        if not os.path.isfile(slug_readme):
            errors.append(f"[Check 14] Companion utility missing required README.md: {slug_readme}")
            check14_ok = False
            continue
        if slug_readme not in resolved_utils_readmes:
            errors.append(f"[Check 14] Companion utility README not indexed in utils/README.md: {slug_readme}")
            check14_ok = False
        with open(slug_readme, encoding="utf-8") as fh:
            slug_text = fh.read()
        for link in extract_local_links(slug_text):
            resolved = os.path.normpath(os.path.join(util_dir, link))
            if is_scratch_path(resolved):
                errors.append(f"[Check 14] Published file {slug_readme} must not link into scratch/: {link} -> {resolved}")
                check14_ok = False
            elif not os.path.exists(resolved):
                errors.append(f"[Check 14] Broken local link in {slug_readme}: {link} -> {resolved}")
                check14_ok = False

    util_py_files = sorted(glob.glob("utils/**/*.py", recursive=True))
    util_py_tested = 0
    with tempfile.TemporaryDirectory() as util_pyc_tmp:
        for idx, py_file in enumerate(util_py_files):
            try:
                py_compile.compile(py_file, cfile=os.path.join(util_pyc_tmp, f"util_{idx}.pyc"), doraise=True)
            except py_compile.PyCompileError as exc:
                errors.append(f"[Check 14] Python compile failure in {py_file}: {exc}")
                check14_ok = False
                continue
            with open(py_file, encoding="utf-8") as fh:
                py_src = fh.read()
            rel_parts = os.path.relpath(py_file, "utils").split(os.sep)
            is_top_level_util_py = len(rel_parts) == 2 and not os.path.basename(py_file).startswith("_")
            if "--self-test" in py_src or is_top_level_util_py:
                proc = subprocess.run(
                    ["bash", runner_sh, py_file, "--self-test"],
                    env=no_pyc_env,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if proc.returncode != 0:
                    detail = (proc.stderr or proc.stdout).strip()
                    errors.append(f"[Check 14] Self-test failed for {py_file} (exit {proc.returncode}): {detail}")
                    check14_ok = False
                else:
                    util_py_tested += 1

    util_sh_files = sorted(glob.glob("utils/**/*.sh", recursive=True))
    for sh_file in util_sh_files:
        if not os.access(sh_file, os.X_OK):
            errors.append(f"[Check 14] Utility shell script is not executable: {sh_file}")
            check14_ok = False
        proc = subprocess.run(["bash", "-n", sh_file], capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout).strip()
            errors.append(f"[Check 14] Bash syntax check failed for {sh_file} (exit {proc.returncode}): {detail}")
            check14_ok = False

    util_json_files = sorted(glob.glob("utils/**/*.json", recursive=True))
    for json_file in util_json_files:
        try:
            with open(json_file, encoding="utf-8") as fh:
                _utils_json.load(fh)
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            errors.append(f"[Check 14] Invalid JSON in {json_file}: {exc}")
            check14_ok = False

    if check14_ok:
        print(
            f"✅ Check 14 passed: utils/README.md valid and {total_utils} companion utility(ies) verified "
            f"({util_py_tested} Python self-tested, {len(util_sh_files)} shell, {len(util_json_files)} JSON)."
        )
else:
    print("✅ Check 14 passed: No companion utilities present (utils/ not yet initialized).")

print("\n--- Summary ---")
print(f"Total articles: {len(all_articles)}")
print(f"Articles with internal links: {linked_articles} ({internal_link_count} total links)")
print(f"Review reports verified: {len(all_reviews)}")
print(f"Archived articles verified: {len(all_archived_articles)}")
print(f"Ideas verified: {total_ideas}")
print(f"Triage items verified: {total_triage}")
print(f"Arcs / Reading Trails verified: {total_arcs} / {total_trails}")
print(f"Companion utilities verified: {total_utils}")
print(f"Markdown files checked for Liquid safety: {liquid_checked_files}")
if os.path.isdir("scratch"):
    scratch_files = sum(len(files) for _, _, files in os.walk("scratch"))
    print(f"Unvalidated scratch/ zone: {scratch_files} file(s) intentionally excluded from Checks 1-14.")

if errors:
    print("\n❌ Verification failed:")
    for err in errors:
        print(" ", err)
    sys.exit(1)

print("\n🎉 All checks passed!")
PY
