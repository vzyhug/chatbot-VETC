# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project state

This repo is the start of an admissions-advisory chatbot for HCT (Trường Cao đẳng Công nghệ TP.HCM, school code C93, website `tuyensinh.vetc.edu.vn`). There is **no code yet**: no build, lint, or test commands exist. The repo contains only the source knowledge base in `data/raw/`. When code is added, update this file with its commands and architecture.

## Data: `data/raw/`

- 22 PDFs, one per training program ("hồ sơ ngành"), named `NN_<program_slug>.pdf` (`01_cong_nghe_ky_thuat_o_to.pdf` … `22_ngon_ngu_nhat.pdf`). The `NN` prefix matches the "HỒ SƠ NGÀNH NN / 22" header inside each file.
- Content is in Vietnamese. It covers full-time college (cao đẳng chính quy) admissions for 2027 and was collected from the HCT website on 16/12/2026.
- Each PDF is 2 pages and follows the same 7 numbered sections, which make natural chunk boundaries for retrieval:
  1. Thông tin tuyển sinh (quota, entry requirements, duration, campus, program code, credits)
  2. Kiến thức và kỹ năng đào tạo
  3. Thực hành và phương pháp học
  4. Cơ hội nghề nghiệp
  5. Tư vấn lựa chọn và giới hạn dữ liệu (who the program suits, source URL)
  6. Mục tiêu và chuẩn năng lực chuyên ngành (from the 2026 learning-outcome document, Quyết định 497/QĐ-CĐCN)
  7. Chính sách và thông tin hỗ trợ tuyển sinh (tuition support, vocational-secondary track)
- The PDFs mark unverified or missing facts explicitly (for example, whether a program gets tuition support, or that specific tuition fees are not in the source). A chatbot built on this data should keep those caveats and not invent the missing figures.

## Extracting text

Use UTF-8 output, because the default encoding garbles Vietnamese diacritics:

```bash
pdftotext -enc UTF-8 -layout data/raw/01_cong_nghe_ky_thuat_o_to.pdf -
```

`pdftotext` (poppler) is available in Git Bash; `pypdf` is also importable from the system Python.
