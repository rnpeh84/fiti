import os
import re

def convert_pydantic_to_ts():
    schema_dir = "api/schemas"
    output_report = []

    if not os.path.exists(schema_dir):
        print("[ERROR] api/schemas/ directory not found.")
        return

    for f in os.listdir(schema_dir):
        if f.endswith(".py") and f != "__init__.py":
            with open(os.path.join(schema_dir, f), 'r') as file:
                content = file.read()
                
                # 1. Class name 추출
                classes = re.findall(r'class\s+(\w+)\(BaseModel\):', content)
                for cls in classes:
                    # 2. Field 추출 (간이 파싱)
                    fields = re.findall(rf'class\s+{cls}\(BaseModel\):([\s\S]*?)(?=\nclass|\Z)', content)
                    if fields:
                        ts_fields = []
                        field_lines = re.findall(r'(\w+):\s*([\w\[\], ]+)', fields[0])
                        for name, py_type in field_lines:
                            # Python to TS type mapping
                            ts_type = "any"
                            if "str" in py_type: ts_type = "string"
                            elif "int" in py_type or "float" in py_type: ts_type = "number"
                            elif "bool" in py_type: ts_type = "boolean"
                            elif "List" in py_type: ts_type = f"{ts_type}[]"
                            
                            ts_fields.append(f"  {name}: {ts_type};")
                        
                        ts_interface = f"export interface {cls} {{\n" + "\n".join(ts_fields) + "\n}"
                        output_report.append(ts_interface)

    print("\n### 🛠 Cross-Stack Type Contract")
    if not output_report:
        print("[INFO] No Pydantic schemas found to bridge.")
    else:
        print("[PASS] Generated TypeScript interfaces for reference:")
        print("\n".join(output_report[:3])) # 상위 3개만 샘플로 출력
        if len(output_report) > 3:
            print(f"\n... and {len(output_report)-3} more interfaces available.")

if __name__ == "__main__":
    convert_pydantic_to_ts()
