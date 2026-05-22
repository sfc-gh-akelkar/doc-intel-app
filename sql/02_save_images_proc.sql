-- 02_save_images_proc.sql
-- Creates a stored procedure that extracts images from AI_PARSE_DOCUMENT results
-- and saves them as JPEG files on a Snowflake stage for multimodal analysis.

USE ROLE TCH_SANDBOX_ROLE;
USE WAREHOUSE EXPLORER_XS_WH;
USE SCHEMA DOC_INTEL_DEMO.DEMO;

CREATE OR REPLACE PROCEDURE SAVE_EXTRACTED_IMAGES(r VARIANT)
RETURNS ARRAY
LANGUAGE PYTHON
RUNTIME_VERSION = '3.9'
PACKAGES = ('pillow', 'snowflake-snowpark-python')
HANDLER = 'run'
AS
$$
import base64
import io
import os
import tempfile
from PIL import Image

def collect_images(data):
    pages = data.get("pages", [])
    for page in pages:
        for image in page.get("images", []):
            img_id = image["id"]
            data_str, image_base64 = image["image_base64"].split(";", 1)
            b64 = image_base64.split(",")[1]
            yield img_id, b64

def run(session, r):
    destination_path = r["DESTINATION_PATH"]
    parse_document_result = r["PARSE_DOCUMENT_RESULT"]
    if not destination_path or not destination_path.startswith("@"):
        return ["Error: destination_path must start with @"]
    uploaded_files = []
    with tempfile.TemporaryDirectory() as temp_dir:
        for image_id, encoded_image in collect_images(parse_document_result):
            image_bytes = base64.b64decode(encoded_image)
            image = Image.open(io.BytesIO(image_bytes))
            image_path = os.path.join(temp_dir, image_id)
            image.save(image_path)
            session.file.put(
                image_path, destination_path, auto_compress=False, overwrite=True
            )
            uploaded_files.append(f"{destination_path}/{image_id}")
            os.remove(image_path)
    return uploaded_files
$$;
