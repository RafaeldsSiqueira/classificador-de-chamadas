import sys
sys.path.append('src')
from classifier import CallClassifier
try:
    c = CallClassifier()
except Exception as e:
    print("Init error:", e)
