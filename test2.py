from functions import connect_to_elasticsearch

es = connect_to_elasticsearch()
index_name = "jobs"

mapping = {
    "mappings": {
        "properties": {
            "JobTitle_Embedding": {"type": "dense_vector"},
            "CleanContent_Embedding": {"type": "dense_vector"},
            "Skills_Embedding": {"type": "dense_vector"},
            "RequiredSkills_Embedding": {"type": "dense_vector"},
            "UID": {"type": "keyword"},
            "SourceKey": {"type": "keyword"},
            "SourceCountry": {"type": "keyword"},
            "SourceUID": {"type": "keyword"},
            "SourceLangCode": {"type": "keyword"},
            "SourceURL": {"type": "keyword"},
            "CrawlTimestamp": {"type": "date"},
            "CompanyName": {"type": "text"},
            "CompanyLogoFileURL": {"type": "keyword"},
            "NormalizedCompanyName": {"type": "keyword"},
            "JobTitle": {"type": "text"},
            "CleanContent": {"type": "text"},
            "RawContent": {"type": "text", "index": False},
            "PostedDate": {"type": "date"},
            "ExpiryDate": {"type": "date"},
            "InsertDate": {"type": "date", "index": False},
            "JobTypeText": {"type": "text"},
            "JobType": {"type": "integer"},
            "JobContractTypeText": {"type": "text"},
            "JobContactText": {"type": "text"},
            "JobContactEmails": {"type": "text"},
            "JobContactPhone": {"type": "keyword"},
            "JobContactEmail": {"type": "keyword"},
            "JobSector": {"type": "text"},
            "JobSectors": {"type": "text"},
            "JobLocation": {"type": "text"},
            "JobLocationCountryCode": {"type": "text"},
            "JobLocationPostalCode": {"type": "keyword"},
            "JobLocationState": {"type": "keyword"},
            "JobLocationRegions": {"type": "keyword"},
            "JobLocationGeoLatLon": {"type": "geo_point"},
            "Requirements": {"type": "text"},
            "Skills": {"type": "text"},
            "RequiredLanguages": {"type": "keyword"},
            "SalaryAmount": {"type": "integer"},
            "SalaryCurrency": {"type": "keyword"},
            "SalaryType": {"type": "integer"},
            "IsHomeOfficeJob": {"type": "boolean"},
            "IsExecutiveJob": {"type": "boolean"},
            "IsApprenticeshipJob": {"type": "boolean"},
            "IsStudentJob": {"type": "boolean"},
            "JobSubCategories": {"type": "keyword"},
            "IsJobdesk": {"type": "boolean"},
            "AllowJobdeskOnly": {"type": "boolean"},
            "JobIsPromoted": {"type": "boolean"},
            "IsRecruiterCompany": {"type": "boolean"},
            "MatchingTags": {"type": "text"},
            "IsDuplicate": {"type": "boolean"},
            "Duplicates": {"type": "keyword", "index": False},
            "SimHash": {"type": "keyword"},
            "DEBUG_JobSector": {"type": "text"},
            "DEBUG_CategoriesStr": {"type": "text"},
            "IsGovernmentJob": {"type": "boolean"},
            "IsFeatured": {"type": "boolean"},
            "IsJobdeskFeatured": {"type": "boolean"},
            "IsVerifiedCompany": {"type": "boolean"}
        }
    }
}

if es.indices.exists(index=index_name):
    es.indices.delete(index=index_name)
es.indices.create(index=index_name, body=mapping)

print(f"Index '{index_name}' created successfully with mapping.")
