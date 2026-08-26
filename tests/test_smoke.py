import pytest

def test_imports():
    import config
    assert config.LOCATION == "us-central1"

def test_sample_data_format():
    import json
    import os
    sample_file = os.path.join("sample_data", "sample_catalog.json")
    assert os.path.exists(sample_file)
    with open(sample_file, "r") as f:
        data = json.load(f)
    assert len(data) >= 5
    assert "sku" in data[0]
    assert "image_url" in data[0]
