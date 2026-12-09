# DeepVerify Evaluation Report

- **Dataset Directory:** `C:\Users\USER\Desktop\AI preciever\deepverify\data\eval`
- **Total Images:** 82 (`real`: 30, `ai`: 52)

## Before vs After Threshold Tuning

| Metric | Before (Pre-Fix Thresholds) | After (Tuned Scorer) |
| --- | ---: | ---: |
| Accuracy | 46.3% | 59.8% |
| Precision (AI) | 90.0% | 88.0% |
| Recall (AI) | 17.3% | 42.3% |
| False Positive Rate (Real flagged AI) | 3.3% | 10.0% |
| TP / FP / TN / FN | 9 / 1 / 29 / 43 | 22 / 3 / 27 / 30 |

## Confusion Matrix (Tuned Scorer)

| Actual \ Predicted | Real (`Likely Authentic` / `Possibly Manipulated`) | AI (`Likely AI-Generated`) |
| --- | ---: | ---: |
| **Actual Real** (30) | 27 | 3 |
| **Actual AI** (52) | 30 | 22 |

### Category Breakdown (Tuned Scorer)

| Actual Class | Likely Authentic | Possibly Manipulated | Likely AI-Generated |
| --- | ---: | ---: | ---: |
| Real | 27 | 0 | 3 |
| AI | 30 | 0 | 22 |

## Per-Image Results (Tuned Scorer)

| File | Actual | Predicted | Confidence | AI Score | Forensic | ELA | FFT | Noise | Signals Agreed |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `real_01_1.jpg` | real | Likely Authentic | 87.4% | 0.124 | 0.013 | 0.028 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `real_02_1.jpg` | real | Likely Authentic | 81.2% | 0.223 | 0.019 | 0.041 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `real_03_1.jpg` | real | Likely Authentic | 92.7% | 0.037 | 0.007 | 0.016 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `real_04_1.jpg` | real | Likely Authentic | 93.9% | 0.004 | 0.016 | 0.035 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `real_05_1.jpg` | real | Likely Authentic | 94.0% | 0.015 | 0.010 | 0.022 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `real_06_1.jpg` | real | Likely Authentic | 93.4% | 0.003 | 0.022 | 0.050 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `real_07_1.jpg` | real | Likely AI-Generated | 70.0% | 0.752 | 0.012 | 0.028 | 0.000 | 0.000 | AI Model |
| `real_08_1.jpg` | real | Likely AI-Generated | 70.0% | 0.891 | 0.007 | 0.015 | 0.000 | 0.000 | AI Model |
| `real_09_1.jpg` | real | Likely Authentic | 93.7% | 0.017 | 0.018 | 0.040 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `real_10_1.jpg` | real | Likely Authentic | 94.1% | 0.002 | 0.012 | 0.027 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `real_11_1.jpg` | real | Likely Authentic | 92.3% | 0.044 | 0.024 | 0.053 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `real_12_1.jpg` | real | Likely Authentic | 92.7% | 0.037 | 0.015 | 0.034 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `real_13_1.jpg` | real | Likely Authentic | 83.6% | 0.185 | 0.043 | 0.030 | 0.000 | 0.100 | AI Model, Forensic Analysis |
| `real_14_1.jpg` | real | Likely Authentic | 85.9% | 0.071 | 0.128 | 0.034 | 0.000 | 0.375 | AI Model, Forensic Analysis |
| `real_15_1.jpg` | real | Likely Authentic | 62.8% | 0.522 | 0.023 | 0.051 | 0.000 | 0.000 | Forensic Analysis |
| `real_16_1.jpg` | real | Likely Authentic | 92.8% | 0.036 | 0.019 | 0.041 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `real_17_1.jpg` | real | Likely Authentic | 87.2% | 0.126 | 0.009 | 0.020 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `real_18_1.jpg` | real | Likely Authentic | 86.1% | 0.145 | 0.009 | 0.020 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `real_19_1.jpg` | real | Likely Authentic | 93.8% | 0.019 | 0.014 | 0.031 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `real_20_1.jpg` | real | Likely Authentic | 77.6% | 0.281 | 0.025 | 0.055 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `real_21_1.jpg` | real | Likely Authentic | 94.3% | 0.012 | 0.007 | 0.015 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `real_22_1.jpg` | real | Likely Authentic | 90.5% | 0.072 | 0.009 | 0.021 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `real_23_1.jpg` | real | Likely Authentic | 84.7% | 0.167 | 0.010 | 0.022 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `real_24_1.jpg` | real | Likely Authentic | 76.4% | 0.301 | 0.010 | 0.023 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `real_25_1.jpg` | real | Likely Authentic | 90.6% | 0.070 | 0.015 | 0.034 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `real_26_1.jpg` | real | Likely Authentic | 80.0% | 0.124 | 0.169 | 0.020 | 0.000 | 0.533 | AI Model |
| `real_27_1.jpg` | real | Likely AI-Generated | 70.0% | 0.756 | 0.010 | 0.022 | 0.000 | 0.000 | AI Model |
| `real_28_1.jpg` | real | Likely Authentic | 92.7% | 0.025 | 0.032 | 0.071 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `real_29_1.jpg` | real | Likely Authentic | 62.9% | 0.520 | 0.024 | 0.052 | 0.000 | 0.000 | Forensic Analysis |
| `real_30_1.jpg` | real | Likely Authentic | 94.0% | 0.006 | 0.014 | 0.031 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai1_01_1.jpg` | ai | Likely Authentic | 69.9% | 0.406 | 0.027 | 0.059 | 0.000 | 0.000 | Forensic Analysis |
| `ai1_02_1.jpg` | ai | Likely Authentic | 90.3% | 0.075 | 0.017 | 0.039 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai1_03_1.jpg` | ai | Likely Authentic | 90.0% | 0.081 | 0.019 | 0.043 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai1_04_1.jpg` | ai | Likely Authentic | 78.3% | 0.271 | 0.020 | 0.045 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai1_05_1.jpg` | ai | Likely Authentic | 68.7% | 0.425 | 0.027 | 0.060 | 0.000 | 0.000 | Forensic Analysis |
| `ai1_06_1.jpg` | ai | Likely Authentic | 67.1% | 0.452 | 0.021 | 0.047 | 0.000 | 0.000 | Forensic Analysis |
| `ai1_07_1.jpg` | ai | Likely Authentic | 90.3% | 0.077 | 0.011 | 0.025 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai1_08_1.jpg` | ai | Likely Authentic | 91.8% | 0.051 | 0.017 | 0.038 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai1_09_1.jpg` | ai | Likely Authentic | 77.4% | 0.284 | 0.027 | 0.060 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai1_10_1.jpg` | ai | Likely Authentic | 91.6% | 0.054 | 0.021 | 0.048 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai1_11_1.jpg` | ai | Likely Authentic | 81.3% | 0.222 | 0.022 | 0.049 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai1_12_1.jpg` | ai | Likely Authentic | 87.6% | 0.120 | 0.015 | 0.033 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai1_13_1.jpg` | ai | Likely Authentic | 81.3% | 0.221 | 0.018 | 0.040 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai1_14_1.jpg` | ai | Likely Authentic | 88.0% | 0.114 | 0.020 | 0.045 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai1_15_1.jpg` | ai | Likely Authentic | 89.9% | 0.083 | 0.019 | 0.043 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai1_16_1.jpg` | ai | Likely Authentic | 85.7% | 0.151 | 0.024 | 0.052 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai1_17_1.jpg` | ai | Likely Authentic | 72.5% | 0.364 | 0.021 | 0.047 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai1_18_1.jpg` | ai | Likely Authentic | 72.0% | 0.372 | 0.018 | 0.041 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai1_19_1.jpg` | ai | Likely AI-Generated | 62.0% | 0.542 | 0.031 | 0.069 | 0.000 | 0.000 | AI Model |
| `ai1_20_1.jpg` | ai | Likely Authentic | 93.0% | 0.032 | 0.017 | 0.037 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai1_21_1.jpg` | ai | Likely Authentic | 92.2% | 0.044 | 0.039 | 0.087 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai1_22_1.jpg` | ai | Likely Authentic | 89.0% | 0.097 | 0.021 | 0.046 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai1_23_1.jpg` | ai | Likely Authentic | 92.6% | 0.039 | 0.024 | 0.054 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai2_01_1.png` | ai | Likely AI-Generated | 65.4% | 0.654 | 0.046 | 0.103 | 0.000 | 0.000 | AI Model |
| `ai2_02_1.png` | ai | Likely AI-Generated | 70.0% | 0.758 | 0.048 | 0.107 | 0.000 | 0.000 | AI Model |
| `ai2_03_1.png` | ai | Likely AI-Generated | 70.0% | 0.745 | 0.046 | 0.102 | 0.000 | 0.000 | AI Model |
| `ai2_04_1.png` | ai | Likely AI-Generated | 70.0% | 0.906 | 0.053 | 0.117 | 0.000 | 0.000 | AI Model |
| `ai2_05_1.png` | ai | Likely AI-Generated | 70.0% | 0.788 | 0.049 | 0.109 | 0.000 | 0.000 | AI Model |
| `ai2_06_1.png` | ai | Likely Authentic | 89.0% | 0.097 | 0.016 | 0.035 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai2_07_1.png` | ai | Likely AI-Generated | 70.0% | 0.858 | 0.035 | 0.077 | 0.000 | 0.000 | AI Model |
| `ai2_08_1.png` | ai | Likely AI-Generated | 67.5% | 0.675 | 0.062 | 0.138 | 0.000 | 0.000 | AI Model |
| `ai2_09_1.png` | ai | Likely Authentic | 69.1% | 0.419 | 0.042 | 0.093 | 0.000 | 0.000 | Forensic Analysis |
| `ai2_10_1.png` | ai | Likely Authentic | 88.8% | 0.101 | 0.037 | 0.082 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai2_11_1.png` | ai | Likely AI-Generated | 70.0% | 0.859 | 0.038 | 0.084 | 0.000 | 0.000 | AI Model |
| `ai2_12_1.png` | ai | Likely AI-Generated | 70.0% | 0.883 | 0.040 | 0.089 | 0.000 | 0.000 | AI Model |
| `ai2_13_1.png` | ai | Likely Authentic | 77.9% | 0.276 | 0.050 | 0.111 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai2_14_1.png` | ai | Likely AI-Generated | 70.0% | 0.886 | 0.047 | 0.104 | 0.000 | 0.000 | AI Model |
| `ai2_15_1.png` | ai | Likely AI-Generated | 70.0% | 0.823 | 0.021 | 0.046 | 0.000 | 0.000 | AI Model |
| `ai2_16_1.png` | ai | Likely Authentic | 78.7% | 0.264 | 0.032 | 0.072 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai2_17_1.png` | ai | Likely AI-Generated | 70.0% | 0.731 | 0.041 | 0.092 | 0.000 | 0.000 | AI Model |
| `ai2_18_1.png` | ai | Likely AI-Generated | 70.0% | 0.941 | 0.028 | 0.062 | 0.000 | 0.000 | AI Model |
| `ai2_19_1.png` | ai | Likely AI-Generated | 70.0% | 0.735 | 0.034 | 0.076 | 0.000 | 0.000 | AI Model |
| `ai2_20_1.png` | ai | Likely AI-Generated | 62.0% | 0.596 | 0.029 | 0.063 | 0.000 | 0.000 | AI Model |
| `ai2_21_1.png` | ai | Likely AI-Generated | 70.0% | 0.904 | 0.045 | 0.100 | 0.000 | 0.000 | AI Model |
| `ai2_22_1.png` | ai | Likely AI-Generated | 62.0% | 0.557 | 0.049 | 0.108 | 0.000 | 0.000 | AI Model |
| `ai2_23_1.png` | ai | Likely Authentic | 87.8% | 0.116 | 0.045 | 0.101 | 0.000 | 0.000 | AI Model, Forensic Analysis |
| `ai2_24_1.png` | ai | Likely AI-Generated | 70.0% | 0.997 | 0.070 | 0.157 | 0.000 | 0.000 | AI Model |
| `ai2_25_1.png` | ai | Likely AI-Generated | 70.0% | 0.757 | 0.052 | 0.115 | 0.000 | 0.000 | AI Model |
| `ai2_26_1.png` | ai | Likely AI-Generated | 70.0% | 0.919 | 0.037 | 0.083 | 0.000 | 0.000 | AI Model |
| `ai2_27_1.png` | ai | Likely AI-Generated | 62.0% | 0.602 | 0.038 | 0.084 | 0.000 | 0.000 | AI Model |
| `ai2_28_1.png` | ai | Likely Authentic | 68.0% | 0.437 | 0.065 | 0.144 | 0.000 | 0.000 | Forensic Analysis |
| `ai2_29_1.png` | ai | Likely Authentic | 61.9% | 0.535 | 0.043 | 0.096 | 0.000 | 0.000 | Forensic Analysis |
