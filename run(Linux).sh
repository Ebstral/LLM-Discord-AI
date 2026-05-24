#!/bin/bash

# console encoding to UTF-8
export LANG=C.UTF-8

echo "========================================"
echo "  Checking and installing dependencies..."
echo "========================================"

python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt

echo
echo "========================================"
echo "  Launching the interface..."
echo "========================================"

python3 GUI.py

if [ $? -ne 0 ]; then
    echo
    echo "[!] An error occurred while executing the script."
    read -p "Press Enter to continue..."
fi