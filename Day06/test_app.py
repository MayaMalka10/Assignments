import io
import json
import base64
import pandas as pd
import pytest
from app import app, calculate_qpcr_from_df, generate_fold_change_chart


def test_calculate_qpcr_valid_data():
    data = {
        "Sample Name": [
            "siNT 10nM", "siNT 10nM",
            "siRRBP1 10nM", "siRRBP1 10nM",
            "siNT 25nM", "siNT 25nM",
            "siRRBP1 25nM", "siRRBP1 25nM",
        ],
        "Target Name": [
            "RRBP1", "GAPDH",
            "RRBP1", "GAPDH",
            "RRBP1", "GAPDH",
            "RRBP1", "GAPDH",
        ],
        "Ct Mean": [
            22.0, 20.0,  # dCt = 2.0 -> ddCt = 0.0 -> FC = 1.0
            23.0, 20.0,  # dCt = 3.0 -> ddCt = 1.0 -> FC = 0.5
            22.0, 20.0,  # dCt = 2.0 -> ddCt = 0.0 -> FC = 1.0
            21.0, 20.0,  # dCt = 1.0 -> ddCt = -1.0 -> FC = 2.0
        ],
    }
    df = pd.DataFrame(data)
    res = calculate_qpcr_from_df(df).set_index("Sample Name")

    assert res.loc["siNT 10nM", "Fold Change"] == pytest.approx(1.0)
    assert res.loc["siRRBP1 10nM", "Fold Change"] == pytest.approx(0.5)
    assert res.loc["siRRBP1 25nM", "Fold Change"] == pytest.approx(2.0)


def test_calculate_qpcr_missing_column():
    df = pd.DataFrame({"Sample Name": ["siNT"], "Target Name": ["RRBP1"]})
    with pytest.raises(ValueError, match="Missing required columns"):
        calculate_qpcr_from_df(df)


def test_calculate_qpcr_missing_target_gene():
    df = pd.DataFrame(
        {
            "Sample Name": ["siNT", "siRRBP1"],
            "Target Name": ["GAPDH", "GAPDH"],
            "Ct Mean": [20.0, 20.5],
        }
    )
    with pytest.raises(ValueError, match="Missing required target gene"):
        calculate_qpcr_from_df(df)


def test_generate_fold_change_chart():
    results_df = pd.DataFrame(
        {
            "Sample Name": ["siNT 10nM", "siRRBP1 10nM"],
            "Fold Change": [1.0, 0.5],
        }
    )
    encoded_img = generate_fold_change_chart(results_df)
    assert isinstance(encoded_img, str) and len(encoded_img) > 100
    raw_bytes = base64.b64decode(encoded_img)
    assert raw_bytes.startswith(b"\x89PNG")


def test_download_excel_route():
    sample_records = [
        {
            "Sample Name": "siNT 10nM",
            "RRBP1 Ct": 22.0,
            "GAPDH Ct": 20.0,
            "dCt": 2.0,
            "Control dCt": 2.0,
            "ddCt": 0.0,
            "Fold Change": 1.0,
        }
    ]
    client = app.test_client()
    response = client.post("/download", data={"results_json": json.dumps(sample_records)})
    assert response.status_code == 200
    downloaded_df = pd.read_excel(io.BytesIO(response.data))
    assert len(downloaded_df) == 1
    assert downloaded_df.loc[0, "Fold Change"] == 1.0