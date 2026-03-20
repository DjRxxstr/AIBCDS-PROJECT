import os
import cv2
import numpy as np
import tensorflow as tf
from seg_dataset import load_image_mask

IMG_DIR = "dataset/images"
MASK_DIR = "masks"

IMG_SIZE = (256, 256)
BATCH_SIZE = 4
EPOCHS = 30

# ----------------------------
# Collect image and mask paths
# ----------------------------

image_paths = sorted([
    os.path.join(IMG_DIR, x)
    for x in os.listdir(IMG_DIR)
    if x.endswith(".jpeg") or x.endswith(".jpg")
])

os.makedirs(MASK_DIR, exist_ok=True)
mask_paths = []
missing_count = 0

for img_path in image_paths:
    stem = os.path.splitext(os.path.basename(img_path))[0]
    mask_path = os.path.join(MASK_DIR, stem + ".png")
    if not os.path.exists(mask_path):
        img = cv2.imread(img_path)
        h, w = img.shape[:2]
        blank_mask = np.zeros((h, w), dtype=np.uint8)
        cv2.imwrite(mask_path, blank_mask)
        missing_count += 1
    mask_paths.append(mask_path)

print(f"Images: {len(image_paths)}")
print(f"Masks:  {len(mask_paths)}  ({missing_count} blank masks created for no-tumor images)")

# ----------------------------
# Create dataset
# ----------------------------

dataset = tf.data.Dataset.from_tensor_slices((image_paths, mask_paths))
dataset = dataset.map(
    lambda x, y: load_image_mask(x, y),
    num_parallel_calls=tf.data.AUTOTUNE
)
dataset = dataset.shuffle(200)
dataset = dataset.batch(BATCH_SIZE)
dataset = dataset.prefetch(tf.data.AUTOTUNE)

print("Dataset ready")

# ----------------------------
# Build U-Net WITH skip connections
# ----------------------------

def build_unet():
    inputs = tf.keras.layers.Input((256, 256, 3))

    c1 = tf.keras.layers.Conv2D(32, 3, activation="relu", padding="same")(inputs)
    c1 = tf.keras.layers.Conv2D(32, 3, activation="relu", padding="same")(c1)
    p1 = tf.keras.layers.MaxPooling2D()(c1)

    c2 = tf.keras.layers.Conv2D(64, 3, activation="relu", padding="same")(p1)
    c2 = tf.keras.layers.Conv2D(64, 3, activation="relu", padding="same")(c2)
    p2 = tf.keras.layers.MaxPooling2D()(c2)

    c3 = tf.keras.layers.Conv2D(128, 3, activation="relu", padding="same")(p2)
    c3 = tf.keras.layers.Conv2D(128, 3, activation="relu", padding="same")(c3)

    u1 = tf.keras.layers.UpSampling2D()(c3)
    u1 = tf.keras.layers.Concatenate()([u1, c2])
    c4 = tf.keras.layers.Conv2D(64, 3, activation="relu", padding="same")(u1)
    c4 = tf.keras.layers.Conv2D(64, 3, activation="relu", padding="same")(c4)

    u2 = tf.keras.layers.UpSampling2D()(c4)
    u2 = tf.keras.layers.Concatenate()([u2, c1])
    c5 = tf.keras.layers.Conv2D(32, 3, activation="relu", padding="same")(u2)
    c5 = tf.keras.layers.Conv2D(32, 3, activation="relu", padding="same")(c5)

    outputs = tf.keras.layers.Conv2D(1, 1, activation="sigmoid")(c5)

    return tf.keras.Model(inputs, outputs)


# ----------------------------
# Focal + Dice loss
# POS_WEIGHT controls how much the model is penalized for missing tumor pixels.
# 5.0 is a good balance — high enough to detect tumors, low enough to avoid
# predicting tumor everywhere.
# ----------------------------

POS_WEIGHT = 5.0

def focal_loss(y_true, y_pred, gamma=2.0):
    eps = tf.keras.backend.epsilon()
    y_pred = tf.clip_by_value(y_pred, eps, 1.0 - eps)
    bce = -(
        POS_WEIGHT * y_true * tf.math.log(y_pred) +
        (1.0 - y_true) * tf.math.log(1.0 - y_pred)
    )
    p_t = y_true * y_pred + (1.0 - y_true) * (1.0 - y_pred)
    focal = bce * tf.pow(1.0 - p_t, gamma)
    return tf.reduce_mean(focal)

def dice_loss(y_true, y_pred, smooth=1e-6):
    y_true_f = tf.reshape(y_true, [tf.shape(y_true)[0], -1])
    y_pred_f = tf.reshape(y_pred, [tf.shape(y_pred)[0], -1])
    intersection = tf.reduce_sum(y_true_f * y_pred_f, axis=1)
    union = tf.reduce_sum(y_true_f, axis=1) + tf.reduce_sum(y_pred_f, axis=1)
    return tf.reduce_mean(1.0 - (2.0 * intersection + smooth) / (union + smooth))

def focal_dice_loss(y_true, y_pred):
    return focal_loss(y_true, y_pred) + dice_loss(y_true, y_pred)


model = build_unet()

model.compile(
    optimizer=tf.keras.optimizers.Adam(learning_rate=3e-4),
    loss=focal_dice_loss,
    metrics=[
        tf.keras.metrics.Precision(name="precision"),
        tf.keras.metrics.Recall(name="recall"),
    ]
)

model.summary()

# ----------------------------
# Callbacks
# ----------------------------

callbacks = [
    tf.keras.callbacks.EarlyStopping(
        monitor="loss", patience=4, restore_best_weights=True, verbose=1
    ),
    tf.keras.callbacks.ReduceLROnPlateau(
        monitor="loss", factor=0.5, patience=2, min_lr=1e-6, verbose=1
    ),
]

# ----------------------------
# Train
# ----------------------------

model.fit(dataset, epochs=EPOCHS, callbacks=callbacks)

# ----------------------------
# Save
# ----------------------------

os.makedirs("models", exist_ok=True)
model.save("models/unet_model.keras")
print("U-Net model saved to models/unet_model.keras")