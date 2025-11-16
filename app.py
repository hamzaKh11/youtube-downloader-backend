# app.py - Main Flask application for Render.com
from flask import Flask, request, send_file, jsonify
from flask_cors import CORS
import subprocess
import tempfile
import os
from pathlib import Path
import logging

# Initialize Flask app
app = Flask(__name__)
CORS(app)  # Enable CORS for all routes

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@app.route('/')
def home():
    """Health check endpoint"""
    return jsonify({
        'status': 'running',
        'message': 'YouTube Segment Downloader API',
        'endpoints': {
            'download': '/api/download (POST)'
        }
    })


@app.route('/api/download', methods=['POST', 'OPTIONS'])
def download_video():
    """Download YouTube video segment"""

    # Handle CORS preflight
    if request.method == 'OPTIONS':
        return '', 200

    try:
        # Get request data
        data = request.get_json()

        if not data:
            return jsonify({'error': 'No data provided'}), 400

        url = data.get('url')
        start_time = data.get('startTime')
        end_time = data.get('endTime')
        quality = data.get('quality', 'best')

        # Validate required fields
        if not all([url, start_time, end_time]):
            return jsonify({'error': 'Missing required fields: url, startTime, endTime'}), 400

        logger.info(
            f"Download request - URL: {url}, Start: {start_time}, End: {end_time}, Quality: {quality}")

        # Create temporary directory
        with tempfile.TemporaryDirectory() as temp_dir:
            output_template = os.path.join(temp_dir, '%(title)s.%(ext)s')

            # Build yt-dlp command
            cmd = [
                'yt-dlp',
                '--download-sections', f'*{start_time}-{end_time}',
                '-f', quality,
                '-o', output_template,
                '--no-playlist',
                '--no-warnings',
                '--quiet',
                '--no-check-certificate',
                url
            ]

            logger.info(f"Executing command: {' '.join(cmd)}")

            # Execute download with timeout
            try:
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=300,  # 5 minute timeout
                    check=True
                )

                logger.info("Download completed successfully")

            except subprocess.TimeoutExpired:
                logger.error("Download timeout")
                return jsonify({'error': 'Download timeout. Try a shorter segment or lower quality.'}), 504

            except subprocess.CalledProcessError as e:
                logger.error(f"Download failed: {e.stderr}")
                return jsonify({'error': f'Download failed: {e.stderr}'}), 500

            # Find the downloaded file
            files = list(Path(temp_dir).glob('*.*'))

            if not files:
                logger.error("No file was downloaded")
                return jsonify({'error': 'No video file was created. Check URL and time parameters.'}), 500

            video_file = files[0]
            logger.info(f"Video file found: {video_file.name}")

            # Send file
            return send_file(
                video_file,
                mimetype='video/mp4',
                as_attachment=True,
                download_name=f'segment_{start_time}-{end_time}.mp4'
            )

    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return jsonify({'error': f'Server error: {str(e)}'}), 500


@app.route('/health')
def health():
    """Health check for Render"""
    return jsonify({'status': 'healthy'}), 200


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 10000))
    app.run(host='0.0.0.0', port=port, debug=False)
