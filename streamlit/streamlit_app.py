import streamlit as st
import json
import base64
import re

st.set_page_config(
    page_title="Document Intelligence",
    page_icon="📄",
    layout="wide",
)

conn = st.connection("snowflake")
session = conn.session()

STAGE_NAME = "DOC_INTEL_DEMO.DEMO.DOC_INTEL_STAGE"
IMAGE_STAGE = "DOC_INTEL_DEMO.DEMO.DOC_INTEL_IMAGES"

st.title("📄 Document Intelligence")
st.caption("AI_PARSE_DOCUMENT — Extract text, tables, and chart data from PDFs")

tab_parse, tab_images, tab_analyze = st.tabs(["Parse Document", "Extracted Images", "Chart Analysis"])

with tab_parse:
    st.subheader("Parse a PDF with AI_PARSE_DOCUMENT")

    files_df = conn.query(f"SELECT RELATIVE_PATH, SIZE FROM DIRECTORY(@{STAGE_NAME}) WHERE RELATIVE_PATH LIKE '%.pdf' ORDER BY RELATIVE_PATH")

    if files_df.empty:
        st.warning("No files found on stage. Upload PDFs to @DOC_INTEL_STAGE first.")
    else:
        col1, col2 = st.columns([2, 1])
        with col1:
            selected_file = st.selectbox("Select PDF", files_df["RELATIVE_PATH"].tolist())
        with col2:
            mode = st.radio("Mode", ["LAYOUT", "OCR"], horizontal=True)

        col3, col4, col5 = st.columns(3)
        with col3:
            page_start = st.number_input("Start page (0-indexed)", min_value=0, value=0)
        with col4:
            page_end = st.number_input("End page (exclusive)", min_value=1, value=5)
        with col5:
            extract_images = st.checkbox("Extract images", value=False)

        if st.button("🔍 Parse Document", type="primary"):
            opts = {
                "mode": mode,
                "page_split": True,
                "page_filter": [{"start": int(page_start), "end": int(page_end)}],
            }
            if extract_images:
                opts["extract_images"] = True

            opts_json = json.dumps(opts).replace("'", "\\'")
            sql = f"""
                SELECT AI_PARSE_DOCUMENT(
                    TO_FILE('@{STAGE_NAME}', '{selected_file}'),
                    PARSE_JSON('{opts_json}')
                ) AS result
            """
            with st.spinner("Parsing document..."):
                result_df = conn.query(sql)

            if not result_df.empty:
                raw = result_df.iloc[0]["RESULT"]
                if isinstance(raw, str):
                    doc = json.loads(raw)
                else:
                    doc = raw

                st.session_state["last_parse"] = doc
                st.session_state["last_file"] = selected_file

                pages = doc.get("pages", [])
                st.success(f"Parsed {len(pages)} page(s)")

                for page in pages:
                    page_idx = page.get("index", "?")
                    content = page.get("content", "")
                    images = page.get("images", [])
                    with st.expander(f"Page {page_idx}" + (f" ({len(images)} images)" if images else ""), expanded=(len(pages) <= 3)):
                        clean_content = re.sub(r'!\[([^\]]*)\]\([^)]+\)', '', content)
                        st.markdown(clean_content)
                        if images:
                            img_cols = st.columns(min(len(images), 4))
                            for idx, img in enumerate(images):
                                b64_str = img.get("image_base64", "")
                                if "," in b64_str:
                                    b64_data = b64_str.split(",", 1)[1]
                                else:
                                    b64_data = b64_str
                                with img_cols[idx % len(img_cols)]:
                                    st.image(base64.b64decode(b64_data), caption=img.get("id", f"img-{idx}"))

with tab_images:
    st.subheader("Images on Stage")

    if st.button("🔄 Refresh Image List"):
        session.sql(f"ALTER STAGE {IMAGE_STAGE} REFRESH").collect()

    img_df = conn.query(f"SELECT RELATIVE_PATH, SIZE FROM DIRECTORY(@{IMAGE_STAGE}) WHERE RELATIVE_PATH LIKE '%.jpeg' OR RELATIVE_PATH LIKE '%.png' ORDER BY RELATIVE_PATH")

    if img_df.empty:
        st.info("No images on stage yet. Parse a document with 'Extract images' enabled, then save to stage.")
    else:
        st.write(f"**{len(img_df)} images** on @{IMAGE_STAGE}")

        save_col, _ = st.columns([1, 2])
        with save_col:
            if st.button("💾 Save Last Parse Images to Stage"):
                if "last_file" not in st.session_state:
                    st.warning("Parse a document first (with Extract images enabled).")
                else:
                    fname = st.session_state.get("last_file", "doc").replace(".pdf", "").replace("/", "_")
                    save_sql = f"""
                        CALL DOC_INTEL_DEMO.DEMO.SAVE_EXTRACTED_IMAGES((
                            SELECT OBJECT_CONSTRUCT(
                                'DESTINATION_PATH', '@{IMAGE_STAGE}/{fname}',
                                'PARSE_DOCUMENT_RESULT', AI_PARSE_DOCUMENT(
                                    TO_FILE('@{STAGE_NAME}', '{st.session_state["last_file"]}'),
                                    PARSE_JSON('{json.dumps({"mode": "LAYOUT", "extract_images": True, "page_split": True})}')
                                )
                            )
                        ))
                    """
                    with st.spinner("Extracting and saving all images (may take a moment)..."):
                        try:
                            result = session.sql(save_sql).collect()
                            st.success(f"Images saved! {result}")
                            session.sql(f"ALTER STAGE {IMAGE_STAGE} REFRESH").collect()
                        except Exception as e:
                            st.error(f"Error: {e}")

        selected_images = st.multiselect("Select images to preview", img_df["RELATIVE_PATH"].tolist(), default=img_df["RELATIVE_PATH"].tolist()[:6])
        if selected_images:
            url_sql = f"""
                SELECT RELATIVE_PATH, GET_PRESIGNED_URL(@{IMAGE_STAGE}, RELATIVE_PATH, 3600) AS url
                FROM DIRECTORY(@{IMAGE_STAGE})
                WHERE RELATIVE_PATH IN ({','.join(f"'{p}'" for p in selected_images)})
                ORDER BY RELATIVE_PATH
            """
            url_df = conn.query(url_sql)
            cols = st.columns(3)
            for idx, row in url_df.iterrows():
                with cols[idx % 3]:
                    st.image(row["URL"], caption=row["RELATIVE_PATH"].split("/")[-1])

with tab_analyze:
    st.subheader("Multimodal Chart Analysis")
    st.markdown("Use **pixtral-large** to interpret chart images and extract structured data.")

    img_df2 = conn.query(f"SELECT RELATIVE_PATH FROM DIRECTORY(@{IMAGE_STAGE}) WHERE RELATIVE_PATH LIKE '%.jpeg' OR RELATIVE_PATH LIKE '%.png' ORDER BY RELATIVE_PATH")

    if img_df2.empty:
        st.info("No images available. Extract images from a document first.")
    else:
        selected_chart = st.selectbox("Select image to analyze", img_df2["RELATIVE_PATH"].tolist(), key="chart_select")

        prompt_options = {
            "Describe Chart": "Describe this image in detail. If it is a chart or graph, identify: 1. The chart type 2. The title or subject 3. The axis labels 4. The key data points and their approximate values 5. Any trends or patterns visible",
            "Extract JSON Data": "Extract all data points from this chart as a JSON array. Each element should have descriptive keys for the category/label and the numeric value. Return ONLY valid JSON, no explanation text.",
            "Healthcare Insights": "Analyze this chart and return a JSON object with: chart_type, title, data_points (array of objects with label and value keys), and key_takeaway summarizing the most important insight for a healthcare administrator. Return ONLY valid JSON.",
            "Custom": None,
        }
        prompt_choice = st.radio("Prompt template", list(prompt_options.keys()), horizontal=True)

        if prompt_choice == "Custom":
            user_prompt = st.text_area("Enter your prompt:", value="Describe what you see in this image.", height=100)
        else:
            user_prompt = prompt_options[prompt_choice]
            st.info(f"**Prompt:** {user_prompt}")

        if st.button("🤖 Analyze with pixtral-large", type="primary"):
            escaped_prompt = user_prompt.replace("'", "''")
            analyze_sql = f"""
                SELECT AI_COMPLETE(
                    'pixtral-large',
                    '{escaped_prompt}',
                    TO_FILE('@{IMAGE_STAGE}', '{selected_chart}')
                ) AS analysis
            """
            with st.spinner("Analyzing image with pixtral-large..."):
                result = conn.query(analyze_sql)

            if not result.empty:
                analysis_text = result.iloc[0]["ANALYSIS"]
                st.markdown("---")
                st.markdown("### Results")

                if prompt_choice in ("Extract JSON Data", "Healthcare Insights"):
                    cleaned = analysis_text.strip()
                    if cleaned.startswith('"') and cleaned.endswith('"'):
                        cleaned = json.loads(cleaned)
                    elif '\\n' in cleaned or '\\"' in cleaned:
                        cleaned = cleaned.replace('\\n', '\n').replace('\\"', '"').replace('\\\\', '\\')
                    first_bracket = -1
                    for i, c in enumerate(cleaned):
                        if c in ('[', '{'):
                            first_bracket = i
                            break
                    last_bracket = -1
                    for i in range(len(cleaned) - 1, -1, -1):
                        if cleaned[i] in (']', '}'):
                            last_bracket = i
                            break
                    if first_bracket >= 0 and last_bracket > first_bracket:
                        json_str = cleaned[first_bracket:last_bracket + 1]
                    else:
                        json_str = cleaned
                    try:
                        data = json.loads(json_str)
                        st.json(data)
                    except (json.JSONDecodeError, TypeError) as e:
                        st.error(f"Json Parse Error: {e}")
                        st.code(analysis_text, language="text")
                else:
                    formatted = analysis_text.replace("\\n", "\n")
                    st.markdown(formatted)

        st.markdown("---")
        st.markdown("### Batch Analysis")
        if st.button("📊 Classify All Images"):
            batch_sql = f"""
                WITH image_files AS (
                    SELECT RELATIVE_PATH
                    FROM DIRECTORY(@{IMAGE_STAGE})
                    WHERE RELATIVE_PATH LIKE '%.jpeg' OR RELATIVE_PATH LIKE '%.png'
                    ORDER BY RELATIVE_PATH
                    LIMIT 10
                )
                SELECT
                    RELATIVE_PATH AS image_file,
                    AI_COMPLETE(
                        'pixtral-large',
                        'Briefly describe this image in one sentence. If it is a chart, state the chart type and what data it shows.',
                        TO_FILE('@{IMAGE_STAGE}', RELATIVE_PATH)
                    ) AS description
                FROM image_files
            """
            with st.spinner("Classifying images (this may take a minute)..."):
                batch_result = conn.query(batch_sql)
            if not batch_result.empty:
                st.dataframe(batch_result, use_container_width=True)
