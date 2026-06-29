import os
from bs4 import BeautifulSoup
import requests
from PIL import Image
import pytesseract
import cv2
import numpy as np
from io import BytesIO
import pandas as pd
import re
import base64
from pdf2image import convert_from_path
import json
import time

API_URL = "http://127.0.0.1:8001/ingest/helpdata"
# API_URL = "http://jdesearchapi.jobdesk.com/ingest/helpdata"
MAX_RETRIES = 3


def preprocess_image_for_ocr(image):
    try:
        if image.mode not in ('RGB', 'L'):
            try:
                image = image.convert('RGB')
            except Exception as e:
                raise ValueError(f"Could not convert image to RGB: {str(e)}")
        img_array = np.array(image)
        if len(img_array.shape) == 2:
            gray = img_array
        elif len(img_array.shape) == 3:
            channels = img_array.shape[2]
            if channels == 4:  # RGBA
                rgb = cv2.cvtColor(img_array, cv2.COLOR_RGBA2RGB)
                gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
            elif channels == 3:  # RGB
                gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
            else:
                raise ValueError(f"Unsupported channel count: {channels}")
        else:
            raise ValueError(f"Unexpected image shape: {img_array.shape}")

        thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
        return thresh
    except Exception as e:
        print(f"Image preprocessing failed: {str(e)}")
        return None


def extract_text_from_image(image_source):
    try:
        if image_source.startswith('data:image'):
            base64_string = image_source.split(',')[1]
            img_data = base64.b64decode(base64_string)
            img = Image.open(BytesIO(img_data))
        elif image_source.startswith('http'):
            response = requests.get(image_source)
            img = Image.open(BytesIO(response.content))
        else:
            img = Image.open(image_source)
        processed_img = preprocess_image_for_ocr(img)
        custom_config = r'--oem 3 --psm 6 -c preserve_interword_spaces=1'
        text = pytesseract.image_to_string(processed_img, config=custom_config)
        return text.rstrip()
    except Exception as e:
        return f"Error processing image: {str(e)}"


def extract_table_from_image(image_source):
    try:
        if image_source.startswith('data:image'):
            base64_string = image_source.split(',')[1]
            img_data = base64.b64decode(base64_string)
            img = Image.open(BytesIO(img_data))
        elif image_source.startswith('http'):
            response = requests.get(image_source)
            img = Image.open(BytesIO(response.content))
        else:
            img = Image.open(image_source)
        processed_img = preprocess_image_for_ocr(img)
        custom_config = r'--psm 6 -c preserve_interword_spaces=1'
        text = pytesseract.image_to_string(processed_img, config=custom_config)
        lines = [line.rstrip() for line in text.split('\n') if line.strip()]
        if lines:
            table_data = []
            for line in lines:
                row = re.split(r'\s{2,}|\t', line)
                table_data.append(row)
            df = pd.DataFrame(table_data)
            return df.to_string(index=False)
        return text
    except Exception as e:
        return f"Error processing table image: {str(e)}"


def extract_text_from_pdf(pdf_path):
    try:
        pages = convert_from_path(pdf_path)
        pdf_text = []
        for page_num, page in enumerate(pages, 1):
            processed_img = preprocess_image_for_ocr(page)
            custom_config = r'--oem 3 --psm 6 -c preserve_interword_spaces=1'
            text = pytesseract.image_to_string(processed_img, config=custom_config)
            pdf_text.append(f"\n{text.rstrip()}\n")
        return '\n'.join(pdf_text)
    except Exception as e:
        return f"Error processing PDF: {str(e)}"


def process_html_file(html_content, base_path=""):
    soup = BeautifulSoup(html_content, 'html.parser')
    output_text = []
    for element in soup.recursiveChildGenerator():
        if isinstance(element, str):
            text = element.strip()
            if text:
                output_text.append(text)
        elif element.name == 'img':
            src = element.get('src', '')
            if not src or src.startswith('blob:'):
                print(f"[INFO] Skipped blob or missing image: {src}")
                continue
            if src.startswith(('http', 'data:image')):
                img_source = src
            else:
                img_source = os.path.join(base_path, src)
                if not os.path.isfile(img_source):
                    print(f"[WARNING] Local image file not found: {img_source}")
                    continue
            alt_text = element.get('alt', '').lower()
            if 'table' in alt_text or 'table' in src.lower():
                table_text = extract_table_from_image(img_source)
                output_text.append(f"\n{table_text}\n")
            else:
                img_text = extract_text_from_image(img_source)
                output_text.append(f"\n{img_text}\n")
    return '\n'.join(line for line in output_text if line.strip())



def send_to_api(data):
    headers = {"Content-Type": "application/json"}
    for attempt in range(MAX_RETRIES):
        try:
            response = requests.post(API_URL, headers=headers, data=json.dumps(data))
            if response.status_code == 200:
                response_data = response.json()
                print(f"API Success - File sent: {response_data}")
                return True
            else:
                print(
                    f"API Error - Attempt {attempt + 1}/{MAX_RETRIES} - Status {response.status_code}: {response.text}")
                print(f"Response Content: {response.content}")
                if attempt < MAX_RETRIES - 1:
                    time.sleep(2 ** attempt)
        except requests.exceptions.RequestException as e:
            print(f"Network Error - Attempt {attempt + 1}/{MAX_RETRIES}: {str(e)}")
            if attempt < MAX_RETRIES - 1:
                time.sleep(2 ** attempt)
    print(f"Failed to send file after {MAX_RETRIES} attempts")
    return False


def process_files(input_directory):
    for filename in os.listdir(input_directory):
        input_path = os.path.join(input_directory, filename)
        try:
            if filename.endswith(('.html', '.htm')):
                with open(input_path, 'r', encoding='utf-8') as file:
                    html_content = file.read()
                cleaned_text = process_html_file(html_content, input_directory)
                if cleaned_text.strip():
                    data = {
                        "filename": filename,
                        "text": cleaned_text
                    }
                    print(f"Processed HTML: {data}")
                    send_to_api(data)
                else:
                    print(f"Skipped empty HTML file: {filename}")
            elif filename.endswith('.pdf'):
                pdf_text = extract_text_from_pdf(input_path)
                if pdf_text.strip():
                    data = {
                        "filename": filename,
                        "text": pdf_text
                    }
                    print(f"Processed PDF: {data}")
                    send_to_api(data)
                else:
                    print(f"Skipped empty PDF file: {filename}")
        except Exception as e:
            print(f"Error processing {filename}: {str(e)}")
            data = {
                "filename": os.path.abspath(input_path),
                "text": f"Error processing file: {str(e)}"
            }
            print(data)
            # send_to_api(data)


def main():
    input_dir = "help"
    print("Starting file processing with text extraction...")
    process_files(input_dir)
    print("Processing complete!")


if __name__ == "__main__":
    main()
