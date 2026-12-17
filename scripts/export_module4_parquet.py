#!/usr/bin/env python3
"""Export P4.8/P4.9 aggregate CSV artifacts to private Parquet files.

Run in Colab/local environment with pyarrow installed. Keep output outside the public repo.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser();p.add_argument('--output-dir',type=Path,default=Path('/content/drive/MyDrive/QQQ_Module4_Private'));a=p.parse_args()
 src=ROOT/'assets/data/exposure';a.output_dir.mkdir(parents=True,exist_ok=True)
 for name in ('scenario_results','historical_exposure_features'):
  df=pd.read_csv(src/f'{name}.csv');target=a.output_dir/f'{name}.parquet';df.to_parquet(target,index=False,engine='pyarrow',compression='zstd');print(f'{target}: {len(df):,} rows')
 print('Private Parquet export complete. Do not upload this output directory to the public GitHub repository.')
if __name__=='__main__':main()
