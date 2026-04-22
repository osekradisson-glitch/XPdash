
from fastapi import FastAPI, File, UploadFile, Form
from fastapi.middleware.cors import CORSMiddleware
import pdfplumber, pandas as pd, re
from datetime import datetime
import io

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

def normalize_test(name):
    name = name.strip()

    # HIV Viral Load ONLY
    if "HIV-1 Viral Load" in name:
        return "HIV Viral Load"

    # HIV Qual ONLY
    if "HIV-1 Qual" in name or "HIV Qual" in name:
        return "HIV Qual"

    return name

def parse_date(date_str, fmt):
    if fmt == "MM/DD/YY":
        return datetime.strptime(date_str, "%m/%d/%y")
    elif fmt == "DD/MM/YY":
        return datetime.strptime(date_str, "%d/%m/%y")
    else:
        return datetime.strptime(date_str, "%Y-%m-%d")

def extract(file, fmt):
    records=[]
    current_assay=None

    with pdfplumber.open(file) as pdf:
        for page in pdf.pages:
            text = page.extract_text()

            assay_match = re.search(r'Assay Name Version Number of Tests\n(.+?)\s+\d+\s+\d+', text)
            if assay_match:
                current_assay = normalize_test(assay_match.group(1))

            rows = re.findall(r'(\d{2}/\d{2}/\d{2})\s+(\d{2}/\d{2}/\d{2})\s+(\d+)', text)

            for start, end, count in rows:
                try:
                    d = parse_date(start, fmt)
                except:
                    continue

                records.append({
                    "Month": d.strftime("%B-%Y"),
                    "Sort": d,
                    "Test": current_assay,
                    "Count": int(count)
                })

    df = pd.DataFrame(records)

    pivot = pd.pivot_table(
        df,
        values="Count",
        index=["Month","Sort"],
        columns="Test",
        aggfunc="sum",
        fill_value=0
    ).reset_index()

    pivot = pivot.sort_values("Sort").drop(columns=["Sort"])

    return pivot

@app.post("/process")
async def process(file: UploadFile = File(...), date_format: str = Form(...)):
    contents = await file.read()
    df = extract(io.BytesIO(contents), date_format)
    return df.to_dict(orient="records")
