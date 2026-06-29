# import hashlib
# import os.path
# import uuid
# import numpy as np
# import requests
# from compound_split import char_split
# from fastapi import FastAPI, HTTPException, Depends, Header, Request, Query, UploadFile, File
# from pydantic import BaseModel, Field
# from elasticsearch import Elasticsearch, ElasticsearchWarning, helpers
# import json
# import warnings
# from sentence_transformers import SentenceTransformer
# from sklearn.metrics.pairwise import cosine_similarity
# from starlette.responses import JSONResponse
# from configs.config import API_TOKEN
# from functions import extract_text_from_pdf, extract_text_from_docx, extract_text_from_image, detect_language, \
#     extract_skills, clean_text, extract_job_skills, connect_to_elasticsearch, generate_content_hash
# warnings.filterwarnings("ignore", category=ElasticsearchWarning)
#
# DATA_FILE = 'IngestedData/bulk.json'
# app = FastAPI(title="ElasticSearch API")
# es = connect_to_elasticsearch()
#
# # model = SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
# # model = SentenceTransformer("BAAI/bge-m3")
# model = SentenceTransformer("sentence-transformers/LaBSE")
#
# SEARCH_INDEX_NAME = "testjobs"
# SYNONYMS_INDEX = "synonyms"
# INGEST_INDEX_NAME = "jobs"
# CV_INDEX_NAME = "cvdata"
#
#
# def get_embedding(text: str, url: str = "http://127.0.0.1:8000/embedding"):
#     data = {"text": text}
#     try:
#         response = requests.post(url, json=data)
#         if response.status_code == 200:
#             return response.json()
#         else:
#             return {"error": f"Request failed with status code {response.status_code}"}
#     except Exception as e:
#         return {"error": str(e)}
#
#
# def verify_api_token(token: str = Header(None)):
#     if token != API_TOKEN:
#         raise HTTPException(status_code=401, detail="Invalid or missing API token")
#
#
# @app.post("/ingest/jobs")
# async def receive_data(request: Request):
#     data = await request.json()
#     uid = data.get("UID")
#     if not uid or not isinstance(uid, (str, int, float)):
#         raise HTTPException(status_code=400, detail="'UID' is required and must be a valid string, int, or float")
#     doc_id = str(uid)
#     index_name = INGEST_INDEX_NAME
#     es = connect_to_elasticsearch()
#     print(es.indices.exists(index=index_name))
#     try:
#         if es.exists(index=index_name, id=doc_id):
#             return JSONResponse(
#                 content={"message": f"Document with UID '{uid}' already exists. Skipping index."},
#                 status_code=200
#             )
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"Elasticsearch check error: {str(e)}")
#     embedding_response = get_embedding(data.get("JobTitle", ""))
#     if "error" in embedding_response:
#         raise HTTPException(status_code=500, detail=embedding_response["error"])
#     data["embedding"] = embedding_response.get("embedding", [])
#     try:
#         response = es.index(index=index_name, id=doc_id, body=data)
#         if response.get("result") in ["created", "updated"]:
#             return JSONResponse(content={"message": "Data indexed successfully"}, status_code=200)
#         else:
#             raise HTTPException(status_code=500, detail="Failed to index data into Elasticsearch")
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"Elasticsearch error: {str(e)}")
#
#
#
# @app.post('/ingest/bulkjobs')
# async def receive_bulk_data(request: Request):
#     try:
#         data_list = await request.json()
#         if not isinstance(data_list, list):
#             raise HTTPException(status_code=400, detail="Invalid JSON format: Expected a list")
#         data_list = data_list[:100]
#     except json.JSONDecodeError:
#         raise HTTPException(status_code=400, detail="Invalid JSON format")
#     es = connect_to_elasticsearch()
#     index_name = INGEST_INDEX_NAME
#     uid_map = {}
#     for record in data_list:
#         if "UID" not in record:
#             raise HTTPException(status_code=400, detail="Each record must contain 'UID'")
#         uid = record["UID"]
#         if not uid or not isinstance(uid, (str, int)):
#             raise HTTPException(status_code=400, detail=f"Invalid UID: {uid}")
#         uid_str = str(uid)
#         uid_map[uid_str] = record
#     existing_docs = es.mget(index=index_name, body={"ids": list(uid_map.keys())})
#     existing_ids = {doc["_id"] for doc in existing_docs["docs"] if doc.get("found")}
#     bulk_data = []
#     skipped_uids = []
#     for uid_str, record in uid_map.items():
#         if uid_str in existing_ids:
#             skipped_uids.append(uid_str)
#             continue
#         embedding_response = get_embedding(record.get("CleanContent", ""))
#         if "error" in embedding_response:
#             raise HTTPException(status_code=500, detail=embedding_response["error"])
#         record["embedding"] = embedding_response.get("embedding", [])
#         bulk_data.append({
#             "_index": index_name,
#             "_id": uid_str,
#             "_source": record
#         })
#     try:
#         if bulk_data:
#             success, failed = helpers.bulk(es, bulk_data)
#         else:
#             success, failed = 0, 0
#         return JSONResponse(content={
#             "message": "Bulk data indexed successfully",
#             "success": success,
#             "failed": failed,
#             "skipped_uids": skipped_uids
#         }, status_code=200)
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"Elasticsearch error: {str(e)}")
#
#
#
# @app.post('/ingest/releasedata')
# async def receive_bulk_helpdata(request: Request):
#     data = await request.json()
#     if not data.get("filename"):
#         raise HTTPException(status_code=400, detail="'filename' is required")
#     if not data.get("text") or data["text"].strip() == "":
#         raise HTTPException(status_code=400, detail="'text' field cannot be empty")
#     embedding_response = get_embedding(data["text"])
#     if "error" in embedding_response:
#         raise HTTPException(status_code=500, detail=embedding_response["error"])
#     data["embedding"] = embedding_response.get("embedding", [])
#     es = connect_to_elasticsearch()
#     index_name = "releasedata"
#     doc_id = str(data['filename'])
#     try:
#         response = es.index(index=index_name, id=doc_id, body=data)
#         if response.get("result") in ["created", "updated"]:
#             return JSONResponse(content={"message": "Data indexed successfully"}, status_code=200)
#         else:
#             raise HTTPException(status_code=500, detail="Failed to index data into Elasticsearch")
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"Elasticsearch error: {str(e)}")
#
# def split_german_word(text):
#     if " " in text:
#         return text
#     else:
#         a, b, c = char_split.split_compound(text)[0]
#         return b + " " + c
#
#
# class SearchRequest(BaseModel):
#     query: str
#     SemanticSearch: bool
#     SynonymSearch: bool
#     size: int = Field(default=10, ge=1, le=100)
#
# @app.post("/search/jobs")
# async def search_jobs(request: SearchRequest):
#     try:
#         if not request.SemanticSearch and not request.SynonymSearch:
#             return {"results": []}
#         results = []
#         if request.SynonymSearch:
#             request_query = split_german_word(request.query)
#             synonym_query = {
#                 "query": {
#                     "term": {
#                         "term": {
#                             "value": request.query,
#                             # "fuzziness": "AUTO"
#                         }
#                     }
#                 },
#                 "size": 1
#             }
#             es = connect_to_elasticsearch()
#             synonym_response = es.search(index=SYNONYMS_INDEX, body=synonym_query)
#             synonym_terms = [request_query]
#             # print(synonym_terms)
#             if synonym_response["hits"]["hits"]:
#                 synonyms = synonym_response["hits"]["hits"][0]["_source"].get("synonyms", [])
#                 synonym_terms.extend(synonyms)
#             keyword_body = {
#                 "query": {
#                     "multi_match": {
#                         "query": " ".join(synonym_terms),
#                         "fields": [
#                             "JobTitle^2",
#                             "CleanContent",
#                         ],
#                         "fuzziness": "AUTO",
#                         "type": "most_fields"
#                     }
#                 },
#                 "size": request.size
#             }
#             response = es.search(index=SEARCH_INDEX_NAME, body=keyword_body)
#             for hit in response["hits"]["hits"]:
#                 doc_id = hit["_id"]
#                 source = hit["_source"]
#                 source.pop("embedding", None)
#                 filtered_result = {
#                     "UID": source.get("UID"),
#                     # "SourceKey": source.get("SourceKey"),
#                     # "SourceURL": source.get("SourceURL"),
#                     "JobTitle": source.get("JobTitle"),
#                     # "CompanyName": source.get("CompanyName")
#                 }
#                 results.append(filtered_result)
#
#         if request.SemanticSearch:
#             embedding = model.encode("query" + request.query).tolist()
#             semantic_body = {
#                 "size": request.size,
#                 "query": {
#                     "function_score": {
#                         "query": {
#                             "bool": {
#                                 # "filter": {"term": {"language": "de"}},
#                                 "must": {"exists": {"field": "embedding"}}
#                             }
#                         },
#                         "functions": [
#                             {
#                                 "script_score": {
#                                     "script": {
#                                         "source": "double sim = cosineSimilarity(params.query_vector, 'embedding'); sim > 0.6 ? sim + 1.0 : 0",
#                                         "params": {"query_vector": embedding}
#                                     }
#                                 }
#                             },
#                             {
#                                 "filter": {
#                                     "multi_match": {
#                                         "query": request.query,
#                                         "fields": ["JobTitle^10"],
#                                         "fuzziness": "AUTO",
#                                         "analyzer": "german",
#                                         "minimum_should_match": "85%"
#                                     }
#                                 },
#                                 "weight": 5.0
#                             }
#                         ],
#                         "score_mode": "sum"
#                     }
#                 }
#             }
#             es = connect_to_elasticsearch()
#             response = es.search(index=SEARCH_INDEX_NAME, body=semantic_body)
#             for hit in response["hits"]["hits"]:
#                 source = hit["_source"]
#                 source.pop("embedding", None)
#                 filtered_result = {
#                     "UID": source.get("UID"),
#                     "JobTitle": source.get("JobTitle"),
#                     "_score": hit["_score"]
#                 }
#                 results.append(filtered_result)
#         seen_ids = set()
#         unique_results = []
#         for item in results:
#             if item["UID"] not in seen_ids:
#                 seen_ids.add(item["UID"])
#                 unique_results.append(item)
#         return {"results": unique_results[:request.size]}
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")
#
#
# @app.post("/ingest/cv")
# async def extract_text(request: Request):
#     try:
#         content = await request.json()
#         if not content:
#             raise HTTPException(status_code=400, detail="Invalid file content")
#         content_main = content["CVText"]
#         AppClientID = content["AppClientID"]
#         CID = content["CID"]
#         lang = detect_language(content_main)
#         # skills = extract_skills(content_main, lang)
#         clean = clean_text(content_main)
#         # skill = " ".join(skills)
#         embedding_response = get_embedding(clean)
#         # skill_embedding = model.encode(skill).tolist()
#         # if "error" in embedding_response:
#         #     raise HTTPException(status_code=500, detail=embedding_response["error"])
#         document = {
#             "AppClientID": AppClientID,
#             "CID": CID,
#             "CVText": clean,
#             # "skills": skills,
#             "embedding": embedding_response.get("embedding", []),
#             # "skill_embedding": skill_embedding
#         }
#         elk = connect_to_elasticsearch()
#         # if elk.exists(index=CV_INDEX_NAME, id=AppClientID):
#         #     return {
#         #         "message": "Duplicate CV detected. This AppClientID is already indexed.",
#         #         "document_id": AppClientID
#         #     }
#         elk.index(index=CV_INDEX_NAME, id=AppClientID, body=document)
#         return {
#             "message": "CV data indexed successfully",
#             "AppClientID": AppClientID,
#             # "indexed_data": document
#         }
#     except HTTPException as he:
#         raise he
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))
#
#
# @app.post("/CvMatcher")
# async def match_cv(request: Request):
#     try:
#         data = await request.json()
#         job_text = data.get("job_text")
#         size = data.get("size")
#         if not job_text:
#             raise HTTPException(status_code=400, detail="Missing 'job_text' in request.")
#         extracted_skills = extract_job_skills(job_text)
#         skills_str = " ".join(extracted_skills)
#         job_embedding = model.encode(skills_str)
#         job_vector = np.array(job_embedding).reshape(1, -1)
#         response = es.search(
#             index=CV_INDEX_NAME,
#             body={
#                 "query": {
#                     "match_all": {}
#                 },
#                 # "_source": ["text", "embedding", "skill_embedding"]
#                 "_source": ["embedding", "AppClientID", "CID", "CVText", "skills"]
#             },
#             size=50
#         )
#         results = []
#         for hit in response["hits"]["hits"]:
#             source = hit["_source"]
#             cv_id = hit["_id"]
#             cv_text = source.get("CVText", "unknown")
#             AppClientID = source.get("AppClientID", "unknown")
#             CID = source.get("CID", "unknown")
#             doc_embedding = np.array(source.get("embedding", []))
#             # skill_embedding = np.array(source.get("skill_embedding", []))
#             # if doc_embedding.size == 0 or skill_embedding.size == 0:
#             if doc_embedding.size == 0:
#                 continue
#             doc_sim = cosine_similarity(job_vector, doc_embedding.reshape(1, -1))[0][0]
#             # skill_sim = cosine_similarity(job_vector, skill_embedding.reshape(1, -1))[0][0]
#             # avg_sim = (doc_sim + skill_sim) / 2
#             # match_percentage = round(avg_sim * 100, 2)
#             match_percentage = round(doc_sim * 100, 2)
#             results.append({
#                 "AppClientID": AppClientID,
#                 "CID": CID,
#                 "CVText": cv_text,
#                 "match_percentage": match_percentage
#             })
#         results.sort(key=lambda x: x["match_percentage"], reverse=True)
#         return {"results": results[:size]}
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")
#
