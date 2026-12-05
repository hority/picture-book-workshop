#!/usr/bin/env python3
"""Start the original Flask app on loopback, without the interactive debugger."""
import os
from server import app

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=int(os.getenv('PORT', '5000')), debug=False, use_reloader=False)
