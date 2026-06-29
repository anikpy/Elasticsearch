from typing import List, Dict, Any, Optional
import aiohttp
import asyncio
import numpy as np
import requests
from compound_split import char_split
from fastapi import FastAPI, HTTPException, Depends, Header, Request, Query, UploadFile, File
from pydantic import BaseModel, Field
from elasticsearch import Elasticsearch, ElasticsearchWarning, helpers
import json
import warnings
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
from starlette.responses import JSONResponse
from configs.config import API_TOKEN
from functions import extract_text_from_pdf, extract_text_from_docx, extract_text_from_image, detect_language, \
    extract_skills, clean_text, extract_job_skills, connect_to_elasticsearch, generate_content_hash, \
    get_embeddings_vastai
import logging
from fastapi import HTTPException
import httpx

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

warnings.filterwarnings("ignore", category=ElasticsearchWarning)

DATA_FILE = 'IngestedData/bulk.json'
app = FastAPI(title="ElasticSearch API")
es = connect_to_elasticsearch()



SEARCH_INDEX_NAME = "jobs"
SYNONYMS_INDEX = "synonyms"
JOB_INDEX_NAME = "jobs"
# CV_INDEX_NAME = "cvdata"
CV_INDEX_NAME = "candidates"
# CV_INDEX_NAME = "cvtest"
RELEASE_INDEX_NAME = "releasedata"

http_session = None

@app.on_event("startup")
async def startup_event():
    global http_session
    connector = aiohttp.TCPConnector(
        limit=20,
        limit_per_host=10,
        keepalive_timeout=30,
        enable_cleanup_closed=True
    )
    timeout = aiohttp.ClientTimeout(total=30)
    http_session = aiohttp.ClientSession(connector=connector, timeout=timeout)

@app.on_event("shutdown")
async def shutdown_event():
    global http_session
    if http_session:
        await http_session.close()


def get_embedding(text: str, url: str = "http://127.0.0.1:8000/embedding"):
    data = {"text": text}
    try:
        response = requests.post(url, json=data)
        if response.status_code == 200:
            return response.json()
        else:
            return {"error": f"Request failed with status code {response.status_code}"}
    except Exception as e:
        return {"error": str(e)}


async def get_embedding_async(text: str, url: str = "http://127.0.0.1:8000/embedding"):
    data = {"text": text}
    try:
        async with http_session.post(url, json=data) as response:
            if response.status == 200:
                return await response.json()
            else:
                return {"error": f"Request failed with status code {response.status}"}
    except asyncio.TimeoutError:
        return {"error": "Request timed out"}
    except Exception as e:
        return {"error": str(e)}

async def get_multiple_embeddings_async(texts: List[str], url: str = "http://127.0.0.1:8000/embedding") -> List[Dict[str, Any]]:
    tasks = [get_embedding_async(text, url) for text in texts]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    processed_results = []
    for result in results:
        if isinstance(result, Exception):
            processed_results.append({"error": str(result)})
        else:
            processed_results.append(result)
    return processed_results

async def process_embeddings_in_batches(texts: List[str], batch_size: int = 20) -> List[Dict[str, Any]]:
    results = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i + batch_size]
        batch_results = await get_multiple_embeddings_async(batch)
        results.extend(batch_results)
        if i + batch_size < len(texts):
            await asyncio.sleep(0.1)
    return results

ELASTICSEARCH_API_URL = "http://jdesearchapi.jobdesk.com/search/jobs"
class ElasticSearchRequest(BaseModel):
    query: str
    search_field: str | None = None
    SemanticSearch: bool = True
    SynonymSearch: bool = False
    size: int = 50
@app.post("/api/search")
async def proxy_elasticsearch(request: ElasticSearchRequest):
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                ELASTICSEARCH_API_URL,
                json=request.dict(exclude_none=True),
                headers={"Content-Type": "application/json"}
            )
        if response.status_code == 200:
            result = response.json()
            return {"result": result}
        else:
            raise HTTPException(
                status_code=response.status_code,
                detail=f"ElasticSearch API error: {response.text[:200]}"
            )
    except httpx.TimeoutException:
        raise HTTPException(status_code=408, detail="ElasticSearch request timed out")
    except httpx.ConnectError:
        raise HTTPException(status_code=503, detail="Cannot connect to ElasticSearch API")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

def verify_api_token(token: str = Header(None)):
    if token != API_TOKEN:
        raise HTTPException(status_code=401, detail="Invalid or missing API token")


@app.post("/ingest/jobs")
async def receive_data(request: Request):
    data = await request.json()
    uid = data.get("UID")
    if not uid or not isinstance(uid, (str, int, float)):
        raise HTTPException(status_code=400, detail="'UID' is required and must be a valid string, int, or float")
    doc_id = str(uid)
    index_name = JOB_INDEX_NAME
    try:
        if es.exists(index=index_name, id=doc_id):
            return JSONResponse(
                content={"message": f"Document with UID '{uid}' already exists. Skipping index."},
                status_code=200
            )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Elasticsearch check error: {str(e)}")
    # embedding_response = await get_embedding_async(data.get("JobTitle", ""))
    embedding_response = get_embeddings_vastai(data.get("JobTitle", ""))
    clean_content = data.get("CleanContent", '')
    clean_content_embed = get_embeddings_vastai(clean_content)
    if "error" in embedding_response:
        raise HTTPException(status_code=500, detail=embedding_response["error"])
    data["JobTitle_Embedding"] = embedding_response
    data["CleanContent_Embedding"] = clean_content_embed
    # return data
    try:
        response = es.index(index=index_name, id=doc_id, body=data)
        if response.get("result") in ["created", "updated"]:
            return JSONResponse(content={"message": "Data indexed successfully"}, status_code=200)
        else:
            raise HTTPException(status_code=500, detail="Failed to index data into Elasticsearch")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Elasticsearch error: {str(e)}")


def split_german_word(text):
    if " " in text:
        return text
    else:
        a, b, c = char_split.split_compound(text)[0]
        return b + " " + c


class SearchRequest(BaseModel):
    query: str
    SemanticSearch: bool
    SynonymSearch: bool
    search_field: Optional[str] = Field(
        default="JobTitle",
        description="Single field to search in"
    )
    size: int = Field(default=10, ge=1, le=100)


@app.post("/search/jobs")
async def search_jobs(request: SearchRequest):
    try:
        logger.info(f"Received search request: {request.dict()}")

        if not request.SemanticSearch and not request.SynonymSearch:
            logger.info("Both SemanticSearch and SynonymSearch are False. Returning empty results.")
            return {"results": []}

        results = []

        # -------------------- SYNONYM SEARCH --------------------
        if request.SynonymSearch:
            logger.info("Performing SynonymSearch...")
            request_query = split_german_word(request.query)
            synonym_query = {
                "query": {"term": {"term": {"value": request.query}}},
                "size": 1
            }
            synonym_response = es.search(index=SYNONYMS_INDEX, body=synonym_query)
            logger.info(f"Synonym response: {synonym_response}")

            synonym_terms = [request_query]
            if synonym_response["hits"]["hits"]:
                synonyms = synonym_response["hits"]["hits"][0]["_source"].get("synonyms", [])
                synonym_terms.extend(synonyms)
            logger.info(f"Final synonym terms: {synonym_terms}")

            keyword_body = {
                "query": {
                    "multi_match": {
                        "query": " ".join(synonym_terms),
                        "fields": [request.search_field],
                        "fuzziness": "AUTO",
                        "type": "most_fields"
                    }
                },
                "size": request.size
            }

            response = es.search(index=SEARCH_INDEX_NAME, body=keyword_body)
            logger.info(f"Keyword search response hits: {len(response['hits']['hits'])}")

            for hit in response["hits"]["hits"]:
                source = hit["_source"]
                for key in list(source.keys()):
                    if key.endswith("_Embedding"):
                        source.pop(key, None)
                filtered_result = source
                filtered_result["_score"] = hit["_score"]
                results.append(filtered_result)

        # -------------------- SEMANTIC SEARCH --------------------
        if request.SemanticSearch:
            logger.info("Performing SemanticSearch...")
            embedding = get_embeddings_vastai(request.query)
            logger.info(f"Generated embedding vector length: {len(embedding)}")

            functions = []
            emb_field = f"{request.search_field}_Embedding"
            functions.append({
                "script_score": {
                    "script": {
                        "source": f"double sim = cosineSimilarity(params.query_vector, '{emb_field}'); sim > 0.6 ? sim + 1.0 : 0",
                        "params": {"query_vector": embedding}
                    }
                }
            })
            functions.append({
                "filter": {
                    "multi_match": {
                        "query": request.query,
                        "fields": [request.search_field],
                        "fuzziness": "AUTO",
                        "analyzer": "german",
                        "minimum_should_match": "85%"
                    }
                },
                "weight": 5.0
            })

            semantic_body = {
                "size": request.size,
                "query": {
                    "function_score": {
                        "query": {"bool": {"must": [{"exists": {"field": emb_field}}]}},
                        "functions": functions,
                        "score_mode": "sum"
                    }
                }
            }

            logger.info(f"Semantic search body: {semantic_body}")
            response = es.search(index=SEARCH_INDEX_NAME, body=semantic_body)
            logger.info(f"Semantic search hits: {len(response['hits']['hits'])}")

            for hit in response["hits"]["hits"]:
                source = hit["_source"]
                for key in list(source.keys()):
                    if key.endswith("_Embedding"):
                        source.pop(key, None)
                filtered_result = source
                filtered_result["_score"] = hit["_score"]
                results.append(filtered_result)

        # -------------------- DEDUPLICATE RESULTS --------------------
        seen_ids = set()
        unique_results = []
        for item in results:
            if item["UID"] not in seen_ids:
                seen_ids.add(item["UID"])
                unique_results.append(item)

        logger.info(f"Returning {len(unique_results[:request.size])} unique results")
        return {"results": unique_results[:request.size]}

    except Exception as e:
        logger.exception("Search failed")
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")


# @app.post("/ingest/cv")
# async def extract_text(request: Request):
#     try:
#         content = await request.json()
#         if not content:
#             raise HTTPException(status_code=400, detail="Invalid file content")
#         content_main = content["CVText"]
#         AppClientID = content["AppClientID"]
#         CID = content["CID"]
#         experience = content['TotalExperience']
#         lang = detect_language(content_main)
#         clean = clean_text(content_main)
#         total_ex = experience[0]['TotalEx']
#
#         # skills = extract_skills(clean, lang)
#         # skills = " ".join(skills)
#         # skills = skills.lower()
#
#         # embedding_response = await get_embedding_async(clean)
#         # embedding_experience = await get_embedding_async(total_ex)
#         embedding_response = get_embeddings_vastai(clean)
#         if "error" in embedding_response:
#             raise HTTPException(status_code=500, detail=embedding_response["error"])
#         document = {
#             "TotalExperience": experience,
#             "AppClientID": AppClientID,
#             "CID": CID,
#             "CVText": clean,
#             "embedding": embedding_response.get("embedding", []),
#             # "experience_embedding": embedding_experience.get("embedding", [])
#         }
#         # print(document)
#         es.index(index=CV_INDEX_NAME, id=AppClientID, body=document)
#         return {
#             "message": "CV data indexed successfully",
#             "AppClientID": AppClientID,
#         }
#     except HTTPException as he:
#         raise he
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

#
# @app.post("/CvMatcher")
# async def match_cv(request: Request):
#     try:
#         data = await request.json()
#         job_text = data.get("job_text")
#         size = data.get("size", 10)
#         ex_year = data.get("experience")
#         if not job_text:
#             raise HTTPException(status_code=400, detail="Missing 'job_text' in request.")
#         if not ex_year:
#             raise HTTPException(status_code=400, detail="Missing 'experience' in request.")
#         job_embedding = model.encode(job_text)
#         experience_embedding = model.encode(ex_year)
#         job_vector = job_embedding.tolist()
#         experience_vector = experience_embedding.tolist()
#         response = es.search(
#             index=CV_INDEX_NAME,
#             body={
#                 "size": 100,
#                 "_source": [
#                     "AppClientID", "CID", "CVText", "TotalExperience"
#                 ],
#                 "query": {
#                     "script_score": {
#                         "query": {
#                             "match_all": {}
#                         },
#                         "script": {
#                             "source": (
#                                 "0.7 * cosineSimilarity(params.query_vector, 'embedding') + "
#                                 "0.3 * cosineSimilarity(params.exp_vector, 'experience_embedding')"
#                             ),
#                             "params": {
#                                 "query_vector": job_vector,
#                                 "exp_vector": experience_vector
#                             }
#                         }
#                     }
#                 }
#             }
#         )
#         results = []
#         for hit in response["hits"]["hits"]:
#             source = hit["_source"]
#             cv_text = source.get("CVText", "unknown")
#             AppClientID = source.get("AppClientID", "unknown")
#             CID = source.get("CID", "unknown")
#             experience_list = source.get("TotalExperience", [])
#             total_ex = experience_list[0]['TotalEx'] if experience_list else "unknown"
#             score = round(hit["_score"] * 100, 2)
#             results.append({
#                 "AppClientID": AppClientID,
#                 "CID": CID,
#                 "CVText": cv_text,
#                 "TotalExperience": total_ex,
#                 "match_percentage": score
#             })
#         results.sort(key=lambda x: x["match_percentage"], reverse=True)
#         return {"results": results[:size]}


    # except Exception as e:
    #     raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")
