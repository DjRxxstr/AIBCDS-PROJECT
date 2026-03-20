import requests
import os

API_URL = "http://127.0.0.1:5000/predict"

# Point this to any real image in your dataset
TEST_IMAGE_PATH = "dataset/images/IMG000002.jpeg" 

print(f"Sending {TEST_IMAGE_PATH} to the AI Pipeline...")

if not os.path.exists(TEST_IMAGE_PATH):
    print("Wait! The test image path is wrong. Check your dataset folder.")
else:
    with open(TEST_IMAGE_PATH, "rb") as img_file:
        files = {"image": img_file}
        response = requests.post(API_URL, files=files)

    if response.status_code == 200:
        data = response.json()
        print("\n--- API RESPONSE ---")
        print(f"Prediction: {data['prediction']}")
        print(f"Confidence: {data['confidence']}%")
        print(f"Overlay Image Generated: {'Yes' if data.get('overlay_image') else 'No'}")
    else:
        print(f"Error! Server returned status code: {response.status_code}")
        print(response.text)