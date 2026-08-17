import json
# Replace 'main' with the name of your python file, 
# and 'app' with your FastAPI instance variable.
from main import app 

def export_swagger():
    # FastAPI's built-in method to generate the OpenAPI schema as a dictionary
    openapi_schema = app.openapi()

    # Write the dictionary to a JSON file
    with open("swagger.json", "w") as file:
        json.dump(openapi_schema, file, indent=2)

    print("Swagger JSON saved to openapi.json")

if __name__ == "__main__":
    export_swagger()