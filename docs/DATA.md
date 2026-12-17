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

## Summary Results

`submission_data/summary/run_summary.csv` contains 80 valid records for Seeds 11–20.

Coverage:
- 4 scenarios
- 2 controllers
- 10 seeds per controller and scenario

All required metric fields are populated.

## Available Raw Seed-Level Data

| Controller | Scenario | Seed |
|---|---|---:|
| Fixed-Time | Low | 11 |
| Fixed-Time | Low | 12 |
| MaxPressure | Low | 11 |

Other seed-specific time-series files are not currently included.

## Google Drive Dataset Package

[Download SmartTraffic Seeds 11–20 Package](https://drive.google.com/file/d/1o4BcCGvaNdTFCxa0b1bpsq10NJyaA46f/view?usp=drive_link)

## Important Note

The summary CSV contains aggregate simulation metrics. It is separate from raw seed-level time-series data. The current package contains partial raw seed-level data and must not be represented as a complete raw dataset.
