#!/usr/bin/env python3
"""
Laysco2009 Investment Club - Startup Script
==========================================

This script helps you start the application with proper configuration
for online access.
"""

import os
import sys
import subprocess
import platform

def check_requirements():
    """Check if required packages are installed"""
    try:
        import flask
        import bcrypt
        print("✅ Required packages are installed")
        return True
    except ImportError as e:
        print(f"❌ Missing required package: {e}")
        print("   Run: pip install -r requirements.txt")
        return False

def setup_environment():
    """Set up environment variables for online access"""
    # Set default environment variables if not already set
    env_vars = {
        'FLASK_HOST': '0.0.0.0',
        'FLASK_PORT': '5000',
        'FLASK_DEBUG': 'False'
    }

    for key, default_value in env_vars.items():
        if key not in os.environ:
            os.environ[key] = default_value
            print(f"📝 Set {key}={default_value}")

def start_application():
    """Start the Flask application"""
    print("🚀 Starting Laysco2009 Investment Club System...")
    print("📍 Configuration:")
    print(f"   Host: {os.environ.get('FLASK_HOST', '127.0.0.1')}")
    print(f"   Port: {os.environ.get('FLASK_PORT', '5000')}")
    print(f"   Debug: {os.environ.get('FLASK_DEBUG', 'False')}")

    try:
        # Import and run the app
        from app import app

        host = os.environ.get('FLASK_HOST', '127.0.0.1')
        port = int(os.environ.get('FLASK_PORT', 5000))
        debug = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'

        print("
🌐 Access URLs:"        print(f"   Local: http://localhost:{port}")
        if host == '0.0.0.0':
            print(f"   Network: http://YOUR_LOCAL_IP:{port}")
            print(f"   Public: http://YOUR_PUBLIC_IP:{port} (requires port forwarding)")
        print("
⚠️  Press Ctrl+C to stop the server
"        # Run the application
        app.run(host=host, port=port, debug=debug)

    except KeyboardInterrupt:
        print("\n🛑 Server stopped by user")
    except Exception as e:
        print(f"❌ Error starting application: {e}")
        return False

    return True

def show_network_info():
    """Show network configuration information"""
    print("\n📋 Network Information:")
    print("Run 'python network_config.py' for detailed network setup information")

def main():
    print("🏦 Laysco2009 Investment Club - Online Startup")
    print("=" * 50)

    # Check requirements
    if not check_requirements():
        sys.exit(1)

    # Setup environment
    setup_environment()

    # Show network info
    show_network_info()

    # Start application
    success = start_application()

    if success:
        print("\n✅ Application started successfully!")
    else:
        print("\n❌ Failed to start application")
        sys.exit(1)

if __name__ == "__main__":
    main()