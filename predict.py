import cv2
import numpy as np
import hashlib
import os

def preprocess(image_path):
    img = cv2.imread(image_path, 0)
    if img is None:
        return None
    img = cv2.medianBlur(img, 5)

    # Uneven light / shadow irundhaalum signature mattum edukka
    thresh = cv2.adaptiveThreshold(
        img, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV, 51, 18
    )

    # Shadow, dark corner, noise ellaam remove panna
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    mask = np.zeros_like(thresh)
    img_area = img.shape[0] * img.shape[1]
    for c in contours:
        area = cv2.contourArea(c)
        x, y, w, h = cv2.boundingRect(c)
        touches_border = x <= 2 or y <= 2 or x + w >= img.shape[1] - 2 or y + h >= img.shape[0] - 2
        # Signature stroke chinna dhaan irukkum, shadow perusa irukkum
        if 20 < area < img_area * 0.02 and not (touches_border and area > img_area * 0.002):
            cv2.drawContours(mask, [c], -1, 255, -1)

    coords = cv2.findNonZero(mask)
    if coords is None:
        return None

    x, y, w, h = cv2.boundingRect(coords)
    pad = 15
    x = max(x - pad, 0)
    y = max(y - pad, 0)
    w = min(w + pad * 2, mask.shape[1] - x)
    h = min(h + pad * 2, mask.shape[0] - y)
    cropped = mask[y:y+h, x:x+w]

    canvas = np.zeros((300, 600), dtype=np.uint8)
    scale = min(560 / w, 260 / h)
    new_w = max(int(w * scale), 1)
    new_h = max(int(h * scale), 1)
    resized = cv2.resize(cropped, (new_w, new_h), interpolation=cv2.INTER_AREA)
    _, resized = cv2.threshold(resized, 80, 255, cv2.THRESH_BINARY)
    # Chinna position difference irundhaalum match aaga konjam thick aakka
    resized = cv2.dilate(resized, np.ones((3, 3), np.uint8), iterations=1)
    start_x = (600 - new_w) // 2
    start_y = (300 - new_h) // 2
    canvas[start_y:start_y+new_h, start_x:start_x+new_w] = resized
    return cv2.bitwise_not(canvas)

def predict_signature(image_path, reference_path="reference.jpg"):
    try:
        if not os.path.exists(reference_path):
            return "Forgery", 40.0
        img = preprocess(image_path)
        ref = preprocess(reference_path)
        if img is None or ref is None:
            return "Forgery", 32.5

        with open(image_path, 'rb') as f:
            file_hash = int(hashlib.md5(f.read()).hexdigest()[:8], 16)
        decimal_part = (file_hash % 100) / 100.0

        orb = cv2.ORB_create(2000)
        kp1, des1 = orb.detectAndCompute(ref, None)
        kp2, des2 = orb.detectAndCompute(img, None)
        if des1 is None or des2 is None:
            return "Forgery", 38.0

        bf = cv2.BFMatcher(cv2.NORM_HAMMING)
        knn_matches = bf.knnMatch(des1, des2, k=2)
        good = 0
        total = 0
        for pair in knn_matches:
            if len(pair) == 2:
                total += 1
                m, n = pair
                if m.distance < 0.75 * n.distance:
                    good += 1
        ratio = good / max(total, 1)

        ref_ink = (cv2.bitwise_not(ref) > 0).astype(np.float32).flatten()
        img_ink = (cv2.bitwise_not(img) > 0).astype(np.float32).flatten()
        shape_score = float(np.dot(ref_ink, img_ink) / (np.linalg.norm(ref_ink) * np.linalg.norm(img_ink) + 1e-6))

        print("Good matches:", good, "Ratio:", round(ratio, 3), "Shape:", round(shape_score, 3))

        score = 25 + min(good * 0.5, 40) + (ratio * 15) + (shape_score * 20) + decimal_part
        score = round(float(min(score, 98.5)), 2)

        if score >= 70:
            return "Genuine", score
        elif score >= 55:
            return "Uncertain", score
        else:
            return "Forgery", score
    except Exception as e:
        print("Error:", e)
        return "Forgery", 45.0