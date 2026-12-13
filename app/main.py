from flask import Flask, request, render_template
from services.webp_to_png import webp_to_png
from services.favicon import create_favicon
from services.png_to_webp import png_to_webp
from services.allowed_file import allowed_file
from services.video_to_webm import video_to_webm
from services.file_extension import file_extension
from services.svg_to_webp import svg_to_webp
from services.video_to_h264 import video_to_h264
from services.optimize_gif import optimize_gif

app = Flask(__name__)
# Track which conversion mode should run (convert vs favicon)
toggle_state = {"mode": "convert"}
@app.route('/')
def index():
    return render_template('index.html',show_popup=False)
##==========================================================
## Get the value of the option to use (Create Image or FavIcon)
##==========================================================
@app.route("/toggle", methods=["POST"])
def toggle() -> str | dict[str, str]:
    global toggle_state
    payload = request.form or (request.get_json(silent=True) or {})
    if payload.get("mode") == "gif-optimize":
        return {"message": "Toggle value received", "mode": "gif-optimize"}
    # Changed by Codex | 2026-12-13
    # Reason: Select GIF optimization through the upload form.
    # Impact: The GIF toggle leaves the shared legacy conversion mode untouched.
    toggle_state["mode"] = payload.get("mode", "convert")
    print(f"Toggle Updated: {toggle_state['mode']}")
    if toggle_state["mode"] == "video-convert":
        return render_template('dialog.html', video_dialog=True)
    else:
        return {"message": "Toggle value received", "mode": toggle_state["mode"]}
##==========================================================
## Upload the file and act according to the toggle value
##==========================================================
@app.route('/upload', methods=['POST'])
def upload_file():
    ##Get the toggle value.
    global toggle_state
    print(f"Toggle Value at Upload: {toggle_state['mode']}")
    response = 1
    print("at upload")
    # Check if the file is present
    if 'file' not in request.files:
        return 'No file part', 400
    file = request.files['file']
    if request.form.get("mode") == "gif-optimize":
        try:
            result = optimize_gif(file)
        except ValueError as error:
            return render_template("index.html", gif_error=str(error)), 400
        except FileNotFoundError:
            app.logger.warning("Gifsicle is unavailable")
            return render_template(
                "index.html", gif_error="Run pnpm install in the app folder to install Gifsicle."
            ), 503
        except OSError:
            app.logger.warning("GIF optimization could not complete")
            return render_template(
                "index.html", gif_error="Could not optimize and save the GIF. Try again."
            ), 500
        return render_template("index.html", gif_result=result)
    # Changed by Codex | 2026-12-13
    # Reason: Dispatch the requested GIF mode before legacy conversions.
    # Impact: GIF uploads get dedicated size reports and errors.
    print(f"file to name", file.filename)
    if file.filename == '':
        return 'No selected file', 400
    #Option to create image or FavIcon
    if toggle_state["mode"] == "favicon":
        ##Create a favicon.
        print("going to favicon")
        response = create_favicon(file)
    elif toggle_state["mode"] == "video-convert-webm":
        if file and file.filename and allowed_file(file.filename):
                print("file to change to webm")
                response = video_to_webm (file)
        else: 
                return 'No correct file', 400 
    elif toggle_state["mode"] == "video-convert-h264":
        if file and file.filename and allowed_file(file.filename):
                print("file to change to h264")
                response = video_to_h264 (file)
        else: 
                return 'No correct file', 400 
    else:
        #Convert image.
        #Check the extension of the  file to define the transformation it.      
        if file and file.filename and allowed_file(file.filename):
            print(f"file to change", file_extension(file.filename))
            if file_extension(file.filename) == 'png':
                print("file to change to png")
                response = png_to_webp (file)
            if file_extension(file.filename) == 'jpeg':
                print("file to change from jpeg to webp")
                response = png_to_webp (file)
            # elif file_extension(file.filename) == 'mp4':
            #     print("file to change to mp4")
            #     response = video_to_webm (file)
            elif file_extension(file.filename) == 'svg':
                print("file to change to svg")
                response = svg_to_webp (file)
                print(response)
            elif file_extension(file.filename) == 'webp':
                print("file to change to svg")
                response = webp_to_png (file)
                print(response)
    
    if (response == 200):    
        return render_template('index.html', show_popup=True, output_folder='Downloads')
    else:
        return render_template('index.html', show_popup=True, output_folder='Error 400')

if __name__ == '__main__':
    app.run(debug=True)
