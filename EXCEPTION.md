# System Exceptions Reference

This document describes the error codes and messages recorded in the database during the document processing pipeline. These codes help business stakeholders identify where and why a document failed to be processed successfully.

## Error Codes Table

| Error Code | Error Message | Meaning | Pipeline Stage |
| :--- | :--- | :--- | :--- |
| **450** | document's schema is not found or yet to be implemented | The system does not have a defined template for this specific document type. | Extraction |
| **451** | LLM failed to extract data | The AI was able to read the document but failed to extract the required information. | Extraction |
| **452** | General LLM failure | A technical failure occurred while communicating with the AI service. | Extraction |
| **460** | document's content is empty | The document was found, but it contains no readable content. | Fetching |
| **461** | error in fetching document content | The system could not retrieve the file from the source. | Fetching |
| **470** | document's type is not supported | The file format (e.g., extension) is not supported by the system. | Processing |
| **471** | error in processing document's content | The system encountered an error while reading or converting the file. | Processing |
| **480** | One or more property validations failed | Data was extracted, but it failed to meet the required business validation rules. | Validation |
| **500** | General Application Error | An unexpected system error occurred. | General |

## Pipeline Overview
The document processing flow consists of four main stages. If an error occurs at any stage, the subsequent steps are skipped, and the corresponding error code is logged:

1. **Fetching**: Retrieving the document file.
2. **Processing**: Loading the file and converting it into a readable format.
3. **Extraction**: Using AI to pull specific data points based on a schema.
4. **Validation**: Checking the extracted data against business rules.
