from typing import List, Dict, Any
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
from main import SearchRequest

warnings.filterwarnings("ignore", category=ElasticsearchWarning)

DATA_FILE = 'IngestedData/bulk.json'
app = FastAPI(title="ElasticSearch API")
es = connect_to_elasticsearch()
JOB_INDEX_NAME = "jobs"


@app.post("/search/jobs")
async def search_jobs(request: SearchRequest):
    try:
        if not request.SemanticSearch and not request.SynonymSearch:
            return {"results": []}
        results = []
        # if request.SynonymSearch:
        #     request_query = split_german_word(request.query)
        #     synonym_query = {
        #         "query": {
        #             "term": {
        #                 "term": {
        #                     "value": request.query,
        #                     # "fuzziness": "AUTO"
        #                 }
        #             }
        #         },
        #         "size": 1
        #     }
        #     synonym_response = es.search(index=SYNONYMS_INDEX, body=synonym_query)
        #     synonym_terms = [request_query]
        #     # print(synonym_terms)
        #     if synonym_response["hits"]["hits"]:
        #         synonyms = synonym_response["hits"]["hits"][0]["_source"].get("synonyms", [])
        #         synonym_terms.extend(synonyms)
        #     keyword_body = {
        #         "query": {
        #             "multi_match": {
        #                 "query": " ".join(synonym_terms),
        #                 "fields": [
        #                     "JobTitle^2",
        #                     "CleanContent",
        #                 ],
        #                 "fuzziness": "AUTO",
        #                 "type": "most_fields"
        #             }
        #         },
        #         "size": request.size
        #     }
        #     response = es.search(index=SEARCH_INDEX_NAME, body=keyword_body)
        #     for hit in response["hits"]["hits"]:
        #         doc_id = hit["_id"]
        #         source = hit["_source"]
        #         source.pop("embedding", None)
        #         filtered_result = {
        #             "UID": source.get("UID"),
        #             # "SourceKey": source.get("SourceKey"),
        #             # "SourceURL": source.get("SourceURL"),
        #             "JobTitle": source.get("JobTitle"),
        #             # "CompanyName": source.get("CompanyName")
        #         }
        #         results.append(filtered_result)

        if request.SemanticSearch:
            # embedding = model.encode("query" + request.query).tolist()
            embedding = get_embeddings_vastai(request.query)
            print(embedding)
        #     semantic_body = {
        #         "size": request.size,
        #         "query": {
        #             "function_score": {
        #                 "query": {
        #                     "bool": {
        #                         # "filter": {"term": {"language": "de"}},
        #                         "must": {"exists": {"field": "embedding"}}
        #                     }
        #                 },
        #                 "functions": [
        #                     {
        #                         "script_score": {
        #                             "script": {
        #                                 "source": "double sim = cosineSimilarity(params.query_vector, 'embedding'); sim > 0.6 ? sim + 1.0 : 0",
        #                                 "params": {"query_vector": embedding}
        #                             }
        #                         }
        #                     },
        #                     {
        #                         "filter": {
        #                             "multi_match": {
        #                                 "query": request.query,
        #                                 "fields": ["JobTitle^10"],
        #                                 "fuzziness": "AUTO",
        #                                 "analyzer": "german",
        #                                 "minimum_should_match": "85%"
        #                             }
        #                         },
        #                         "weight": 5.0
        #                     }
        #                 ],
        #                 "score_mode": "sum"
        #             }
        #         }
        #     }
        #     response = es.search(index=SEARCH_INDEX_NAME, body=semantic_body)
        #     for hit in response["hits"]["hits"]:
        #         source = hit["_source"]
        #         source.pop("embedding", None)
        #         filtered_result = {
        #             "UID": source.get("UID"),
        #             "JobTitle": source.get("JobTitle"),
        #             "_score": hit["_score"]
        #         }
        #         results.append(filtered_result)
        # seen_ids = set()
        # unique_results = []
        # for item in results:
        #     if item["UID"] not in seen_ids:
        #         seen_ids.add(item["UID"])
        #         unique_results.append(item)
        # return {"results": unique_results[:request.size]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")