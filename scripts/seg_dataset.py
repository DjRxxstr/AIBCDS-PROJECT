import tensorflow as tf
import os

IMG_SIZE = (256,256)

def load_image_mask(img_path, mask_path):

    # load image
    img = tf.io.read_file(img_path)
    img = tf.image.decode_image(img, channels=3)
    img.set_shape([None, None, 3])   # FIX: define shape
    img = tf.image.resize(img, IMG_SIZE)
    img = img / 255.0

    # load mask
    mask = tf.io.read_file(mask_path)
    mask = tf.image.decode_image(mask, channels=1)
    mask.set_shape([None, None, 1])  # FIX
    mask = tf.image.resize(mask, IMG_SIZE)
    mask = mask / 255.0

    return img, mask