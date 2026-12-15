import cv2
import os

def predict_signature(filepath):
    # Reference signature
    ref_path = "genuine.jpg"
    
    # Reference illana Genuine nu solladha!
    if not os.path.exists(ref_path):
        return "No Reference Found", 0

    img1 = cv2.imread(ref_path, 0)
    img2 = cv2.imread(filepath, 0)

    if img1 is None or img2 is None:
        return "Forged", 90.0

    # ORB - Signature oda Points ah Kandupidi
    orb = cv2.ORB_create(nfeatures=500)
    kp1, des1 = orb.detectAndCompute(img1, None)
    kp2, des2 = orb.detectAndCompute(img2, None)

    if des1 is None or des2 is None:
        return "Forged", 85.0

    # Match pannu
    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    matches = bf.match(des1, des2)
    matches = sorted(matches, key=lambda x: x.distance)

    # Nalla Match ethana?
    good = [m for m in matches if m.distance < 60]
    
    # Total la ethana % Match?
    total = len(matches)
    if total == 0:
        return "Forged", 88.0
    
    score = (len(good) / total) * 100
    print(f"Match Score: {score}, Total: {total}, Good: {len(good)}")

    if score > 30:
        return "Genuine", round(score, 1)
    else:
        return "Forged", round(100 - score, 1)