import hashlib
import html
import re
import requests
import spacy
import textacy
import torch
from elasticsearch import Elasticsearch
from sentence_transformers import SentenceTransformer, util
from textacy import extract
from typing import Union, List
import fitz
from docx import Document
from PIL import Image
import pytesseract
import io
from langdetect import detect
import PyPDF2

from testapi import headers

EMBEDDING_URL = "http://127.0.0.1:8000/embedding"
SKILL_SECTION_PATTERN = r"(skills|technical skills|proficiencies|kenntnisse|fähigkeiten|kompetenzen)\s*[:\-]?\s*(.*?)(?=\n[A-ZÄÖÜ]|$)"
en_nlp = spacy.load("en_core_web_sm")
de_nlp = spacy.load("de_core_news_lg")
# model = SentenceTransformer("sentence-transformers/LaBSE")

# def sentence_embedding_model():
#     # models = SentenceTransformer("sentence-transformers/LaBSE")
#     # models = SentenceTransformer("BAAI/bge-m3")
#     models = SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
#     return models



def normalize_text_for_hashing(text: str) -> str:
    text = text.lower()
    text = re.sub(r'[^a-z0-9\s]', '', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def generate_content_hash(text: str) -> str:
    normalized = normalize_text_for_hashing(text)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

def extract_text_from_pdf(file_bytes: bytes) -> str:
    text = ""
    with fitz.open("pdf", file_bytes) as doc:
        for page in doc:
            text += page.get_text()
    return text

def extract_text_from_docx(file_bytes: bytes) -> str:
    doc = Document(io.BytesIO(file_bytes))
    return "\n".join(para.text for para in doc.paragraphs)

def extract_text_from_image(file_bytes: bytes) -> str:
    image = Image.open(io.BytesIO(file_bytes))
    return pytesseract.image_to_string(image)

def detect_language(text: str) -> str:
    try:
        return detect(text[:100])
    except Exception:
        return "en"

def extract_skills(text: str, lang: str) -> List[str]:
    if lang == "de":
        nlp = spacy.load("de_core_news_sm")
    else:
        nlp = spacy.load("en_core_web_sm")
    doc = nlp(text)
    skills = set()
    for chunk in doc.noun_chunks:
        filtered_tokens = [token.text for token in chunk if token.pos_ != "DET"]
        chunk_text = " ".join(filtered_tokens).strip()
        if (len(chunk_text.split()) <= 4
                and any(t.pos_ in ["NOUN", "PROPN"] for t in chunk)
                and len(chunk_text) > 2):
            skills.add(chunk_text)
    return sorted(skills)


def clean_text(text: str) -> str:
    if not text:
        return ""
    text = html.unescape(text)
    text = text.replace('\xa0', ' ').replace('\u200b', ' ')
    text = re.sub(r'<[^>]+>', ' ', text)
    text = re.sub(r'\b[\w\.-]+@[\w\.-]+\.\w+\b', ' ', text)
    text = re.sub(r'\(?\b\d{3}[\s\-]?\d{3}[\s\-]?\d{4}\b', ' ', text)
    text = re.sub(r'[^\w\s.,:;!?()\[\]\-]', ' ', text)
    text = re.sub(r'[\s\n\r\t]+', ' ', text)
    return text.strip()


def extract_job_skills(text: str) -> List[str]:
    lang = detect_language(text)
    text = clean_text(text.lower())
    nlp = en_nlp if lang == "en" else de_nlp
    doc = nlp(text)
    skills = set()
    for chunk in doc.noun_chunks:
        filtered_tokens = [token.text for token in chunk if token.pos_ != "DET"]
        chunk_text = " ".join(filtered_tokens).strip()
        if (len(chunk_text.split()) <= 4
                and any(t.pos_ in ["NOUN", "PROPN"] for t in chunk)
                and len(chunk_text) > 2):
            skills.add(chunk_text)
    return sorted(skills)


def connect_to_elasticsearch():
    es = Elasticsearch([{'scheme': 'http', 'host': '192.248.144.183', 'port': 80}])
    if not es.ping():
        raise ValueError("Elasticsearch connection failed!")
    return es


def extract_pdf_text(pdf_file: bytes) -> str:
    reader = PyPDF2.PdfReader(io.BytesIO(pdf_file))
    return "\n".join(page.extract_text() or "" for page in reader.pages).strip()


def extract_skills_by_language(text: str, lang: str) -> List[str]:
    nlp = en_nlp if lang == "en" else de_nlp
    doc = nlp(text.lower())
    skills = set()

    for match in re.finditer(SKILL_SECTION_PATTERN, text, re.DOTALL | re.IGNORECASE):
        for line in match.group(2).strip().split("\n"):
            line_doc = nlp(line.strip())
            noun_chunks = textacy.extract.noun_chunks(line_doc, min_freq=1)
            for chunk in noun_chunks:
                if len(chunk.text.split()) <= 3:
                    skills.add(chunk.text.strip())

    noun_chunks = textacy.extract.noun_chunks(doc, min_freq=1)
    for chunk in noun_chunks:
        if len(chunk.text.split()) <= 3 and any(token.pos_ in ["NOUN", "PROPN"] for token in chunk):
            skills.add(chunk.text.strip())

    return sorted(skills)

def get_embeddings(text: str) -> torch.Tensor:
    response = requests.post(EMBEDDING_URL, json={"text": text})
    response.raise_for_status()
    embedding = response.json()["embedding"]
    return torch.tensor(embedding)

# def calculate_similarity(cv_skills: List[str], job_skills: List[str]) -> float:
#     cv_embeddings = torch.stack([get_embeddings(skill) for skill in cv_skills])
#     job_embeddings = torch.stack([get_embeddings(skill) for skill in job_skills])
#     similarity_matrix = util.cos_sim(cv_embeddings, job_embeddings)
#     best_similarities = similarity_matrix.max(dim=1).values
#     return round(best_similarities.mean().item() * 100, 2)

def calculate_similarity(cv_skills: List[str], job_skills: List[str]) -> float:
    job_embeddings = torch.stack([get_embeddings(skill) for skill in job_skills])
    similarity_matrix = util.cos_sim(
        torch.stack([get_embeddings(skill) for skill in cv_skills]),
        job_embeddings
    )
    best_similarities = similarity_matrix.max(dim=1).values
    return round(best_similarities.mean().item() * 100, 2)

def calculate_similarity_two(cv_embedd, job_embedd):
    similarity_matrix = util.cos_sim(cv_embedd, job_embedd)
    best_similarities = similarity_matrix.max(dim=1).values
    return round(best_similarities.mean().item() * 100, 2)

vastai_embedding_url = "http://142.127.68.223:13468/embedding"

def get_embeddings_vastai(text: str):
    header = {
        'Authorization': 'Bearer KJHGKSAJGOOIERYNMNXCASGKJHGKJFHGKJHFGUIERNVBNXBNSKDJBG'
    }
    response = requests.post(vastai_embedding_url, json={"text": text}, headers=header)
    response.raise_for_status()
    embedding = response.json()
    return embedding

# print(get_embeddings_vastai("Hello World"))
