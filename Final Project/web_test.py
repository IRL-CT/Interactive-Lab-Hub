from flask import Flask

app = Flask(__name__)

@app.route("/")
def home():
    return """
    <html>
    <body style="background:#15121f;color:white;
                 text-align:center;padding-top:20vh;
                 font-family:Arial;">
        <h1>MANIFEST</h1>
        <p>A Tangible AI Manifestation Experience</p>
        <p style="color:#90EE90;">
            Raspberry Pi Connected Successfully
        </p>
    </body>
    </html>
    """

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
