#!/usr/bin/env bash
# Render the three JORS submission documents to PDF.
#
# Usage: bash scripts/render_jors_pdfs.sh [output-directory]
# Requires Pandoc with Typst support and Typst. PDFs default to paper/.

set -euo pipefail

paper_dir=$(cd -- "$(dirname -- "$0")/../paper" && pwd)
output_dir=${1:-"$paper_dir"}
mkdir -p -- "$output_dir"
output_dir=$(cd -- "$output_dir" && pwd)
cd -- "$paper_dir"

# Keep literal JSON escapes and straight quotes in the abstract example.
markdown=markdown-raw_tex-smart
# Citeproc already renders the references. Native Typst citations add an empty bibliography.
pdf_options=(--from="$markdown" --to=typst-citations --pdf-engine=typst -V 'mainfont=Libertinus Serif')

# Resolve citations in standalone Markdown so the front matter survives.
# Render citeproc autolinks as visible text for the Typst PDF writer.
for document in jors_metapaper jors_response_to_reviewers; do
  pandoc "$document.md" --from="$markdown" --to="$markdown" --standalone \
    --citeproc --bibliography=paper.bib |
    sed -E 's#<((https?://|mailto:)[^>]+)>#\1#g' |
    pandoc "${pdf_options[@]}" -o "$output_dir/$document.pdf"
done

pandoc jors_cover_letter.md "${pdf_options[@]}" -o "$output_dir/jors_cover_letter.pdf"
printf 'Rendered JORS PDFs in %s\n' "$output_dir"
