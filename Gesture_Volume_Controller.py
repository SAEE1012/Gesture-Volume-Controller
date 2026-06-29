#!/usr/bin/env python
# coding: utf-8

# In[1]:


#Import necessary libraries for computer vision, math, time, and volume control
import cv2                         # OpenCV for camera and image processing
import numpy as np                # NumPy for numerical operations (like interpolation)
import mediapipe as mp            # MediaPipe for hand tracking
import autopy                     # Autopy for controlling the mouse
import time                       # Time for Frames Per Second (FPS) calculation and click cooldown
from math import hypot            # For calculating distance between fingers

#These are for controlling system volume
from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

#Set the webcam resolution
wCam = 640    # width of camera window
hCam = 480    # height of camera window

# 🖱️ Mouse movement and click smoothing setup
frameR = 100             # Margin from edge of screen (avoid shaky behavior at edges)
smoothening = 7          # Controls how smooth the mouse movement is
prevX, prevY = 0, 0      # Previous cursor position
currX, currY = 0, 0      # Current cursor position
lastClick = 0            # Timer to prevent accidental multiple clicks

# Volume bar related variables
vol = 0                  # Current volume level
volBar = 400             # Position of the volume bar for display
volPercent = 0           # Volume in percentage (0 to 100)

# Get the screen width and height for accurate cursor mapping
screen_w, screen_h = autopy.screen.size()

# Initialize system volume control using pycaw
devices = AudioUtilities.GetSpeakers()  # Get the default speaker
interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)  # Activate control
volume = cast(interface, POINTER(IAudioEndpointVolume))  # Get volume interface
volRange = volume.GetVolumeRange()       # Get min and max volume levels
minVol = volRange[0]
maxVol = volRange[1]

# Initialize webcam and set dimensions
cap = cv2.VideoCapture(0)      # Start webcam
cap.set(3, wCam)               # Width
cap.set(4, hCam)               # Height

# ✋ Initialize Mediapipe Hand detection
mpHands = mp.solutions.hands
hands = mpHands.Hands(max_num_hands=2)  # Detect up to 2 hands
mpDraw = mp.solutions.drawing_utils  # Utility to draw landmarks

pTime = 0   # For calculating FPS (Frames Per Second)

# Start an infinite loop to read frames from webcam
while True:
    success, img = cap.read()         # Capture frame
    img = cv2.flip(img, 1)            # Flip for mirror effect (natural user interaction)
    imgRGB = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)  # Convert to RGB (required by MediaPipe)
    results = hands.process(imgRGB)   # Run hand detection

    #👋If any hand landmarks are detected
    if results.multi_hand_landmarks:
        for i in range(len(results.multi_hand_landmarks)):
            hand = results.multi_hand_landmarks[i]   # Get landmarks of hand
            label = results.multi_handedness[i].classification[0].label  # Check if Left/Right hand

            lmList = []   # List to store all landmark positions
            for id, lm in enumerate(hand.landmark):
                cx = int(lm.x * wCam)   # Convert normalized coordinates to pixel values
                cy = int(lm.y * hCam)
                lmList.append((id, cx, cy))

            mpDraw.draw_landmarks(img, hand, mpHands.HAND_CONNECTIONS)  # Draw hand joints

            # 👉 Right hand controls the mouse
            if label == "Right":
                x1, y1 = lmList[8][1], lmList[8][2]     # Index finger tip
                x2, y2 = lmList[12][1], lmList[12][2]   # Middle finger tip

                index_up = lmList[8][2] < lmList[6][2]      # Check if index finger is up
                middle_up = lmList[12][2] < lmList[10][2]   # Check if middle finger is up

                if index_up and not middle_up:
                    # 🖱️ Move the mouse
                    xp = np.interp(x1, (frameR, wCam - frameR), (0, screen_w))  # Map to screen X
                    yp = np.interp(y1, (frameR, hCam - frameR), (0, screen_h))  # Map to screen Y

                    currX = prevX + (xp - prevX) / smoothening   # Smooth movement
                    currY = prevY + (yp - prevY) / smoothening

                    autopy.mouse.move(screen_w - currX, currY)  # Move the mouse cursor
                    prevX, prevY = currX, currY

                    # Draw a small circle on index tip
                    cv2.circle(img, (x1, y1), 10, (255, 0, 255), cv2.FILLED)

                if index_up and middle_up:
                    # 🖱️ Click if fingers are close together
                    distance = hypot(x1 - x2, y1 - y2)
                    if distance < 35 and time.time() - lastClick > 0.5:
                        autopy.mouse.click()
                        lastClick = time.time() # Update click timer
                        cv2.circle(img, (x1, y1), 15, (0, 255, 0), cv2.FILLED)

            # 🖐️ Left hand controls volume
            if label == "Left":
                x1, y1 = lmList[4][1], lmList[4][2]     # Thumb tip
                x2, y2 = lmList[8][1], lmList[8][2]     # Index finger tip

                length = hypot(x2 - x1, y2 - y1)        # Distance between thumb and index

                vol = np.interp(length, [30, 200], [minVol, maxVol])       # Map to volume level
                volBar = np.interp(length, [30, 200], [400, 150])          # Map to visual bar
                volPercent = np.interp(length, [30, 200], [0, 100])        # Map to percentage

                volume.SetMasterVolumeLevel(vol, None)  # Set the actual system volume

                # Draw line and circles between fingers
                cv2.line(img, (x1, y1), (x2, y2), (100, 255, 100), 2)
                cv2.circle(img, (x1, y1), 8, (100, 255, 100), cv2.FILLED)
                cv2.circle(img, (x2, y2), 8, (100, 255, 100), cv2.FILLED)

    # 📊 Draw the volume bar UI
    cv2.rectangle(img, (30, 150), (50, 400), (0, 100, 200), 4)                   # Outline
    cv2.rectangle(img, (30, int(volBar)), (50, 400), (200, 200, 0), cv2.FILLED)  # Fill
    cv2.putText(img, str(int(volPercent)) + ' %', (20, 430),                    # Percentage text
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (200, 200, 0), 2)

    # 🎞️ Calculate and show FPS (Frames Per Second)
    cTime = time.time()
    fps = 1 / (cTime - pTime + 0.00001)   # Add tiny value to prevent division by zero
    pTime = cTime
    cv2.putText(img, "FPS: " + str(int(fps)), (480, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 0), 2)

    # 🖼️ Show the webcam feed
    cv2.imshow("Hand Gesture Control", img)
    if cv2.waitKey(1) & 0xFF == ord('q'):   # Press 'q' to quit
        break

# 🧹 Clean up
cap.release()
cv2.destroyAllWindows()
