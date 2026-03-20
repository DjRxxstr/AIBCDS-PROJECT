import requests
import base64
import os

# --- 1. CONFIG ---
URL = "http://127.0.0.1:5000/predict"
# Pick a raw image from your dataset (NOT a mask, a real X-ray)
TEST_IMAGE_PATH = "dataset/images/IMG002025.jpeg" 
OUTPUT_FOLDER = "test_results"

os.makedirs(OUTPUT_FOLDER, exist_ok=True)

def save_base64_img(base64_str, filename):
    with open(os.path.join(OUTPUT_FOLDER, filename), "wb") as f:
        f.write(base64.b64decode(base64_str))

# --- 2. SEND REQUEST ---
print(f"Sending {TEST_IMAGE_PATH} to the server...")

if not os.path.exists(TEST_IMAGE_PATH):
    print(f"Error: {TEST_IMAGE_PATH} not found!")
else:
    with open(TEST_IMAGE_PATH, "rb") as f:
        files = {"file": f}
        response = requests.post(URL, files=files)

    if response.status_code == 200:
        data = response.json()
        print("\n--- SERVER RESPONSE ---")
        print(f"Diagnosis  : {data['label']}")
        print(f"Confidence : {data['confidence']}%")
        
        # Save the images
        save_base64_img(data['original_image'], "1_original.jpg")
        save_base64_img(data['unet_mask_image'], "2_unet_overlay.jpg")
        save_base64_img(data['cropped_tumor_image'], "3_tumor_crop.jpg")
        save_base64_img(data['gradcam_image'], "4_gradcam_heatmap.jpg")
        
        print(f"\nSUCCESS! Check the '{OUTPUT_FOLDER}' folder to see the results.")
    else:
        print(f"FAILED! Server returned: {response.text}")