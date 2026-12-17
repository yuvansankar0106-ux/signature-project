import cv2
import numpy as np
import hashlib
import os

def predict_signature(image_path, reference_path="reference.jpg"):
    try:
        img = cv2.imread(image_path, 0)
        if img is None:
            return "Forgery", 42.0
        img = cv2.resize(img, (400, 200))
        _, thresh = cv2.threshold(img, 150, 255, cv2.THRESH_BINARY_INV)
        ink_ratio = np.count_nonzero(thresh) / thresh.size
        if ink_ratio < 0.01:
            return "Forgery", 32.5
        with open(image_path, 'rb') as f:
            file_hash = int(hashlib.md5(f.read()).hexdigest()[:8], 16)
        decimal_part = (file_hash % 100) / 100.0
        if not os.path.exists(reference_path):
            return "Forgery", 40.0
        ref = cv2.imread(reference_path, 0)
        if ref is None:
            return "Forgery", 40.0
        ref = cv2.resize(ref, (400, 200))
        orb = cv2.ORB_create(1000)
        kp1, des1 = orb.detectAndCompute(ref, None)
        kp2, des2 = orb.detectAndCompute(img, None)
        if des1 is None or des2 is None:
            return "Forgery", 38.0
        bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
        matches = bf.match(des1, des2)
        good = len([m for m in matches if m.distance < 45])
        ratio = good / max(len(matches), 1)
        print("Good matches:", good, "Ratio:", ratio)
        score = 35 + min(good * 0.25, 40) + (ratio * 20) + decimal_part
        score = round(float(score), 2)
        if score >= 70:
            return "Genuine", score
        elif score >= 55:
            return "Uncertain", score
        else:
            return "Forgery", score
    except Exception as e:
        print("Error:", e)
        return "Forgery", 45.0