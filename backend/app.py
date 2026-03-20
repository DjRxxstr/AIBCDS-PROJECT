import os
import cv2
import numpy as np
import tensorflow as tf
from flask import Flask, request, jsonify
from flask_cors import CORS
import base64

app = Flask(__name__)
CORS(app)

# --- LOAD MODELS ---
print("Loading Models...")
UNET_MODEL_PATH       = 'models/unet_model.keras'
# IMPORTANT: Ensure this matches the new model you downloaded from Kaggle!
CLASSIFIER_MODEL_PATH = 'models/bone_cancer_model_final.h5' 

unet_model       = tf.keras.models.load_model(UNET_MODEL_PATH,       compile=False)
classifier_model = tf.keras.models.load_model(CLASSIFIER_MODEL_PATH, compile=False)

print(f"Classifier output shape: {classifier_model.output_shape}")
print("Models loaded successfully!")

LAST_CONV_LAYER = 'top_activation'

def get_base64_image(img_array):
    _, buffer = cv2.imencode('.jpg', img_array)
    return base64.b64encode(buffer).decode('utf-8')

def generate_gradcam(img_array, model, last_conv_layer_name):
    img_tensor = tf.cast(img_array, tf.float32)
    last_conv_layer = model.get_layer(last_conv_layer_name)
    grad_model = tf.keras.models.Model(
        inputs=model.inputs[0],
        outputs=[last_conv_layer.output, model.output]
    )

    with tf.GradientTape() as tape:
        tape.watch(img_tensor)
        outputs = grad_model(img_tensor, training=False)
        last_conv_output = outputs[0]
        preds = outputs[1]

        preds = tf.convert_to_tensor(preds)
        if len(preds.shape) == 1:
            class_channel = preds
        elif preds.shape[-1] == 1:
            class_channel = preds[:, 0]
        else:
            class_channel = preds[:, 1]

    grads = tape.gradient(class_channel, last_conv_output)
    if grads is None:
        raise ValueError(f"No gradients found for layer '{last_conv_layer_name}'.")

    pooled_grads     = tf.reduce_mean(grads, axis=(0, 1, 2))
    last_conv_output = last_conv_output[0]
    heatmap          = last_conv_output @ pooled_grads[..., tf.newaxis]
    heatmap          = tf.squeeze(heatmap)
    heatmap          = tf.maximum(heatmap, 0) / (tf.math.reduce_max(heatmap) + 1e-10)
    return heatmap.numpy()

@app.route('/predict', methods=['POST'])
def predict():
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400

    file = request.files['file']

    try:
        # Read raw image (Defaults to BGR)
        file_bytes = np.frombuffer(file.read(), np.uint8)
        img_bgr = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)

        if img_bgr is None:
            return jsonify({'error': 'Could not decode image.'}), 400

        # Convert to RGB for ALL AI Models
        img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)

        # --- STAGE 1: U-Net segmentation (STRICT MODE) ---
        unet_input = cv2.resize(img_rgb, (256, 256)).astype(np.float32) / 255.0
        unet_input = np.expand_dims(unet_input, axis=0)

        # FIX 1: Require 90% confidence from U-Net to draw a pixel (was 0.5)
        raw_mask_pred = unet_model.predict(unet_input)[0]
        pred_mask = (raw_mask_pred > 0.90).astype(np.uint8)

        # "Surgeon's Cleanup"
        mask_2d = np.squeeze(pred_mask)
        contours, _ = cv2.findContours(mask_2d, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        valid_tumor_found = False
        if contours:
            largest_contour = max(contours, key=cv2.contourArea)
            
            # FIX 2: The Size Filter. Ignore tiny hallucinated specks.
            # Adjust '300' up or down depending on how big real tumors are in the 256x256 mask
            if cv2.contourArea(largest_contour) > 300: 
                valid_tumor_found = True
                clean_mask = np.zeros_like(mask_2d)
                cv2.drawContours(clean_mask, [largest_contour], -1, 1, thickness=cv2.FILLED)
                pred_mask = clean_mask
            else:
                pred_mask = np.zeros_like(mask_2d) # Erase the hallucination
        else:
            pred_mask = mask_2d

        # --- STAGE 2: THE GATEKEEPER ---
        orig_h, orig_w = img_rgb.shape[:2]
        full_size_mask = cv2.resize(pred_mask, (orig_w, orig_h), interpolation=cv2.INTER_NEAREST)

        y_coords, x_coords = np.where(full_size_mask > 0)

        # If U-Net found nothing OR the mask was too small, stop the pipeline!
        if not valid_tumor_found or len(y_coords) == 0 or len(x_coords) == 0:
            print("Gatekeeper: No valid tumor detected. Returning 'Normal'.")
            blank_heatmap = np.zeros_like(img_bgr)
            return jsonify({
                'label':               'Normal (No Tumor Detected)',
                'confidence':          100.0,
                'original_image':      get_base64_image(img_bgr),
                'unet_mask_image':     get_base64_image(img_bgr), 
                'cropped_tumor_image': get_base64_image(img_bgr), 
                'gradcam_image':       get_base64_image(blank_heatmap), 
                'message':             'Healthy bone structure detected.'
            })

        # --- STAGE 3: THE PERFECT CROP ---
        y_min, y_max = np.min(y_coords), np.max(y_coords)
        x_min, x_max = np.min(x_coords), np.max(x_coords)

        # Physically cut the tumor out of the RAW RGB image (No black backgrounds!)
        cropped_img_rgb = img_rgb[y_min:y_max, x_min:x_max]
        
        # Resize the tight crop to 224x224 for the classifier
        classifier_input_img = cv2.resize(cropped_img_rgb, (224, 224))
        classifier_input = np.expand_dims(classifier_input_img, axis=0).astype(np.float32)

        # --- STAGE 4: CLASSIFICATION ---
        raw_pred = classifier_model.predict(classifier_input)

        if hasattr(raw_pred, 'shape'):
            if len(raw_pred.shape) > 1 and raw_pred.shape[-1] > 1:
                prediction = float(raw_pred[0][1])
            elif len(raw_pred.shape) > 1:
                prediction = float(raw_pred[0][0])
            else:
                prediction = float(raw_pred[0])
        else:
            prediction = float(raw_pred[0][0])

        is_malignant = prediction > 0.50
        label        = "Malignant" if is_malignant else "Benign"
        confidence   = round(prediction * 100 if is_malignant else (1 - prediction) * 100, 2)

        # --- STAGE 5: GRAD-CAM ON THE CROP, MAPPED TO FULL IMAGE ---
        # Generate heatmap specifically on the 224x224 crop
        heatmap_crop = generate_gradcam(classifier_input, classifier_model, LAST_CONV_LAYER)
        heatmap_crop = cv2.resize(heatmap_crop, (224, 224))
        heatmap_colored_crop = cv2.applyColorMap(np.uint8(255 * heatmap_crop), cv2.COLORMAP_JET)

        # Resize the colored heatmap to exactly match the bounding box dimensions
        box_w = x_max - x_min
        box_h = y_max - y_min
        
        if box_w > 0 and box_h > 0:
            heatmap_box = cv2.resize(heatmap_colored_crop, (box_w, box_h))
        else:
            heatmap_box = heatmap_colored_crop

        # Paste the heatmap onto the full X-ray exactly where the tumor is
        superimposed_full = img_bgr.copy()
        if box_w > 0 and box_h > 0:
            roi = superimposed_full[y_min:y_max, x_min:x_max]
            blended_roi = cv2.addWeighted(roi, 0.6, heatmap_box, 0.4, 0)
            superimposed_full[y_min:y_max, x_min:x_max] = blended_roi

        # --- STAGE 6: Prepare frontend images ---
        # Full red mask for U-Net
        red_mask = np.zeros_like(img_bgr)
        red_mask[:, :, 2] = full_size_mask * 255 # Pure red in BGR
        unet_overlay_full = cv2.addWeighted(img_bgr, 0.7, red_mask, 0.3, 0)

        # Send the isolated tumor crop back to the UI (converted back to BGR for display)
        tumor_crop_bgr = cv2.cvtColor(cropped_img_rgb, cv2.COLOR_RGB2BGR)

        return jsonify({
            'label':               label,
            'confidence':          confidence,
            'original_image':      get_base64_image(img_bgr),             
            'unet_mask_image':     get_base64_image(unet_overlay_full),   
            'cropped_tumor_image': get_base64_image(tumor_crop_bgr),      
            'gradcam_image':       get_base64_image(superimposed_full),   
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500
    
if __name__ == '__main__':
    app.run(debug=True, port=5000)