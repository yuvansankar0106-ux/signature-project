import os
import numpy as np
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import Conv2D, MaxPooling2D, Flatten, Dense
from tensorflow.keras.preprocessing.image import ImageDataGenerator

model = Sequential([
    Conv2D(32, (3,3), activation='relu', input_shape=(128,128,1)),
    MaxPooling2D((2,2)),
    Conv2D(64, (3,3), activation='relu'),
    MaxPooling2D((2,2)),
    Flatten(),
    Dense(128, activation='relu'),
    Dense(1, activation='sigmoid')
])
model.compile(optimizer='adam', loss='binary_crossentropy', metrics=['accuracy'])

datagen = ImageDataGenerator(rescale=1./255, validation_split=0.2)
train = datagen.flow_from_directory('dataset', target_size=(128,128), color_mode='grayscale', class_mode='binary', subset='training')
val = datagen.flow_from_directory('dataset', target_size=(128,128), color_mode='grayscale', class_mode='binary', subset='validation')
model.fit(train, validation_data=val, epochs=10)
os.makedirs('models', exist_ok=True)
model.save('models/signature_cnn.keras')
print("Model Saved!")