#!/usr/bin/env python3
"""
Laysco2009 Investment Club - Network Configuration Helper
========================================================

This script helps you configure your system for online access.
"""

import socket
import subprocess
import sys
import os

def get_local_ip():
    """Get the local IP address of this machine"""
    try:
        # Create a socket to get local IP
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))  # Connect to Google DNS
        local_ip = s.getsockname()[0]
        s.close()
        return local_ip
    except Exception as e:
        print(f"❌ Could not determine local IP: {e}")
        return None

def get_public_ip():
    """Get the public IP address"""
    try:
        import requests
        response = requests.get('https://api.ipify.org?format=json', timeout=5)
        return response.json()['ip']
    except Exception as e:
        print(f"⚠️  Could not get public IP: {e}")
        print("   You can check your public IP at: https://whatismyipaddress.com")
        return None

def check_port_open(port=5000):
    """Check if port is open"""
    try:
        import socket
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        result = sock.connect_ex(('127.0.0.1', port))
        sock.close()
        return result == 0
    except:
        return False

def main():
    print("🌐 Laysco2009 Investment Club - Network Configuration")
    print("=" * 55)

    # Get local IP
    local_ip = get_local_ip()
    if local_ip:
        print(f"🏠 Local IP Address: {local_ip}")
        print(f"   📱 Local Access URL: http://{local_ip}:5000")
    else:
        print("❌ Could not determine local IP address")

    # Get public IP
    public_ip = get_public_ip()
    if public_ip:
        print(f"🌍 Public IP Address: {public_ip}")
        print(f"   🌐 Public Access URL: http://{public_ip}:5000")
        print("   ⚠️  Note: Public access requires port forwarding on your router")
    else:
        print("ℹ️  Public IP not available")

    # Check if Flask app is running
    if check_port_open(5000):
        print("✅ Flask application appears to be running on port 5000")
    else:
        print("❌ Flask application does not appear to be running on port 5000")
        print("   Run: python app.py")

    print("\n📋 Next Steps:")
    print("1. Start your Flask application: python app.py")
    print("2. Test local access: http://localhost:5000")
    print("3. Test network access: http://" + (local_ip or "YOUR_IP") + ":5000")
    print("4. For public access, configure port forwarding on your router")
    print("5. Share the appropriate URL with your members")

    print("\n🔒 Security Reminders:")
    print("- Use strong passwords for all accounts")
    print("- Consider using HTTPS for production")
    print("- Regularly backup your database")
    print("- Monitor access logs")

    print("\n📖 For detailed deployment instructions, see: DEPLOYMENT_GUIDE.md")

if __name__ == "__main__":
    main()