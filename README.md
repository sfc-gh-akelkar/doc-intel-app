# Document Intelligence App

Extract text, tables, charts, and images from PDF documents using Snowflake Cortex AI — all in SQL.

## What This App Does

A Streamlit-in-Snowflake application with three capabilities:

1. **Parse Document** — Extract structured text and tables from PDFs using `AI_PARSE_DOCUMENT` (LAYOUT or OCR mode). Supports page-range selection and image extraction.
2. **Extracted Images** — Browse and preview chart/graph images extracted from documents, saved to a Snowflake stage.
3. **Chart Analysis** — Use `pixtral-large` (multimodal vision model) to interpret chart images and extract structured data as JSON.

## Architecture

```
PDFs (uploaded to stage)
  --> AI_PARSE_DOCUMENT (LAYOUT mode)
    --> Structured Markdown text + extracted images (base64)
      --> SAVE_EXTRACTED_IMAGES procedure (saves to image stage)
        --> AI_COMPLETE with pixtral-large (reads chart images)
          --> Structured JSON data points
```

## Prerequisites

- Snowflake account with Cortex AI enabled
- Role with `CREATE DATABASE`, `CREATE STAGE`, `CREATE PROCEDURE` permissions
- PDF documents to analyze

## Quickstart

### Step 1: Run SQL Setup

Execute the scripts in order:

```sql
-- sql/01_setup.sql   (creates database, schema, and stages)
-- sql/02_save_images_proc.sql  (creates the image extraction procedure)
```

### Step 2: Upload PDFs

In Snowsight, navigate to **Databases > DOC_INTEL_DEMO > DEMO > Stages > DOC_INTEL_STAGE**, click **+ Files**, and upload your PDFs.

### Step 3: Deploy Streamlit App

Option A — via Snowsight UI:
1. Navigate to **Projects > Streamlit**
2. Click **+ Streamlit App**
3. Select database `DOC_INTEL_DEMO`, schema `DEMO`
4. Paste the contents of `streamlit/streamlit_app.py`

Option B — via Snow CLI:
```bash
cd streamlit/
snow streamlit deploy --connection your-connection-name
```

### Step 4: Use the App

Open the deployed Streamlit app. Select a PDF, choose parse mode (LAYOUT or OCR), and click Parse. Extract images from charts, then analyze them with the multimodal model.

## SQL Scripts

| Script | Purpose |
|--------|---------|
| `sql/01_setup.sql` | Create database, schema, and two stages (PDFs + images) |
| `sql/02_save_images_proc.sql` | Stored procedure to extract and save images from parsed documents |

## Key Capabilities Demonstrated

| Feature | Snowflake Function | What It Does |
|---------|-------------------|--------------|
| Text extraction | `AI_PARSE_DOCUMENT` (LAYOUT) | Extracts text with headers, tables, and reading order as Markdown |
| OCR | `AI_PARSE_DOCUMENT` (OCR) | Fast raw text extraction from scanned documents |
| Image extraction | `AI_PARSE_DOCUMENT` + `extract_images: true` | Pulls embedded charts/graphs as base64 JPEGs |
| Chart interpretation | `AI_COMPLETE` with `pixtral-large` | Vision model reads chart images and returns structured data |
| Batch processing | SQL over `DIRECTORY()` | Process all staged documents in a single query |

## Project Structure

```
doc-intel-app/
├── README.md
├── sql/
│   ├── 01_setup.sql
│   └── 02_save_images_proc.sql
├── streamlit/
│   ├── streamlit_app.py
│   ├── environment.yml
│   └── snowflake.yml
└── .gitignore
```
