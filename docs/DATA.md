# Simulation Dataset

## Dataset Overview

This project evaluates two traffic signal control approaches:

- Fixed-Time
- MaxPressure

Four traffic demand scenarios are included:

- Low
- Normal
- High
- Peak

## Experimental Dataset Coverage

The complete Seeds 11-20 dataset contains:

- 80 seed-level traffic CSV files
- 80 seed-specific TripInfo XML files
- 80 corresponding records in run_summary.csv

Coverage:
- 4 scenarios
- 2 controllers
- 10 seeds per controller and scenario

## Summary Results

The package includes run_summary.csv with 80 records for Seeds 11-20.

All required metric fields are populated.

## Raw Dataset Structure

- seed_data/fixed_time/
- seed_data/max_pressure/
- raw/
- summary/run_summary.csv

## Google Drive Dataset Package

[Download SmartTraffic Seeds 11-20 Complete Dataset](https://drive.google.com/file/d/1UopGWA-cDV3fZSqn3m9C0lXiIBJmSDQV/view?usp=drive_link)

## Verification

The final ZIP package was verified:

- Traffic CSV files: 80
- TripInfo XML files: 80
- Summary records: 80
- Missing CSV files: 0
- Missing XML files: 0

This package contains the complete raw seed-level dataset for Seeds 11-20.
