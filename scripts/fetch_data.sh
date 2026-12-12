#!/usr/bin/env bash
# Downloads the Brazilian E-Commerce Public Dataset by Olist into data/raw.
# Official source: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce (CC BY-NC-SA 4.0).
# Option A (recommended): Kaggle CLI, with your own API token in ~/.kaggle/kaggle.json
#   kaggle datasets download -d olistbr/brazilian-ecommerce -p data/raw --unzip
# Option B: download the zip from the Kaggle page by hand and unzip it into data/raw.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data/raw
if command -v kaggle >/dev/null 2>&1; then
  kaggle datasets download -d olistbr/brazilian-ecommerce -p data/raw --unzip
else
  echo "Kaggle CLI not found. Download the dataset from Kaggle and unzip it into data/raw/." >&2
  exit 1
fi
ls data/raw
