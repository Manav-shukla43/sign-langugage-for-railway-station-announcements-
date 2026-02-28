from flask import Flask, render_template, request, redirect, url_for, flash, Response, send_from_directory
from urllib.parse import quote_plus, unquote_plus
from nltk.tokenize import sent_tokenize
import re
import json
import datetime
import users
# Add this line below 'import users'
from sqlitedb import close_db

from dotenv import load_dotenv, find_dotenv

load_dotenv(find_dotenv())

from logics.chunker import chunkerserver
from logics.converter import complexToSimple
from logics.compoundconverter import compoundToSimple
from logics.simpleconverter import simpleToISL
from logics.discover import getSentenceType
from logics.sigml.sigml import hamNoSysToSigml
from logics.punjabi.punjabi import punjabiToISL
from logics.isldictionary import getCategories, getElements, searchElements
from logics.announcements.listAnnouncements import staticAnnouncements, airportStaticAnnouncements
from logics import providers
import users

enable_registerations = False

prereplacements = {
    "’": "'",
    "‘": "'",
    " ": " ",
    "“": "\"",
    "”": "\"",
    ";": ",",
    "\"": "",
}

app = Flask(__name__)
app.secret_key = "thisissomethingsecret"
app.jinja_env.filters['quote_plus'] = lambda u: quote_plus(u)
app.app_context().push()


@app.route('/')
def homepage():
    users.logged_in()
    return render_template("homepage.html")


@app.route('/login', methods=['GET', 'POST'])
def login_page():
    users.logged_in()
    if request.method == "POST":
        if request.form.get("username", None) and request.form.get("password", None):
            username = request.form['username']
            password = request.form['password']
            users.login(username, password)
            if users.logged_in():
                flash("You have successfully logged in.", "success")
                return redirect(url_for("homepage"))
            else:
                flash("Invalid Email or Password.", "danger")
        else:
            flash("Kindly fill in your Email Address and  Password.", "danger")
    return render_template("login.html")


@app.route('/register', methods=['GET', 'POST'])
def register_page():
    users.logged_in()
    if request.method == "POST":
        if request.form.get("username", None) and request.form.get("password", None) and request.form.get(
                "confirmpassword", None):
            username = request.form['username']
            password = request.form['password']
            confirmpassword = request.form['confirmpassword']
            if password == confirmpassword:
                users.register(username, password)
            else:
                flash("Passwords do not match.", "danger")
        else:
            flash("Kindly fill in your Email Address, Password and Confirm Password.", "danger")
    return render_template("register.html", disabled=not enable_registerations)


@app.route('/logout')
@users.login_required
def logout_page():
    users.logout()
    return redirect(url_for("homepage"))


@app.route('/about')
def about():
    users.logged_in()
    return render_template("about.html")


@app.route('/chunker', methods=['GET', 'POST'])
@users.login_required
def chunker():
    if request.method == "POST":
        rawtext = request.form['rawtext']
        result = chunkerserver(rawtext)
        return render_template("chunker.html", input=result["text"].split('\n'), results=result["result"].split('\n'))
    else:
        return render_template("chunker.html")


@app.route('/convert', methods=['GET', 'POST'])
@users.login_required
def converter():
    if request.method == "POST":
        rawtext = request.form['rawtext']
        for x in prereplacements:
            rawtext = rawtext.replace(x, prereplacements[x])
        raw = rawtext.split("\r\n")
        # preprocessed = [x.strip() for x in raw if x.strip()]
        partial = [x.strip() for x in raw if x.strip()]
        preprocessed = []
        for x in partial:
            preprocessed.extend(sent_tokenize(x))
        result = None

        typeof = request.form.get('submit', "ComplexToSimple")
        if typeof == "AutoDetectToISL":
            result = []
            for x in preprocessed:
                print(f"Processing Sentence: {x}")
                if x.strip():
                    complexResult = complexToSimple(x.strip())
                    if complexResult[1]:
                        result.append("Simple: \t" + complexResult[0])
                        result.append("ISL: \t\t" + simpleToISL(complexResult[0])[0])
                    else:
                        compoundResult = compoundToSimple(x.strip())
                        if compoundResult[1]:
                            result.append("Simple: \t" + compoundResult[0])
                            result.append("ISL: \t\t" + simpleToISL(compoundResult[0])[0])
                        else:
                            result.append("Simple: \t" + x.strip())
                            result.append("ISL: \t\t" + simpleToISL(x.strip())[0])
                    result.append("======================")
        elif typeof == "ComplexToSimple":
            result = [complexToSimple(x.strip(), debug=True)[0] for x in preprocessed if x.strip()]
        elif typeof == "compoundToSimple":
            result = [compoundToSimple(x.strip(), debug=True)[0] for x in preprocessed if x.strip()]
        elif typeof == "CompoundToISL":
            result = [simpleToISL(compoundToSimple(x.strip())[0])[0] for x in preprocessed if x.strip()]
        elif typeof == "ComplexToISL":
            result = [simpleToISL(complexToSimple(x.strip())[0])[0] for x in preprocessed if x.strip()]
        elif typeof == "SimpleToISL":
            result = [simpleToISL(x.strip())[0] for x in preprocessed if x.strip()]
        elif typeof == "GetSentenceType":
            result = [getSentenceType(x.strip()) for x in preprocessed if x.strip()]
        if result:
            return render_template("converter.html", input="\r\n".join(raw), results="\r\n".join(result), type=typeof)
        else:
            flash(f"Method {typeof} not Supported yet.", "danger")
            return render_template("converter.html", input="\r\n".join(raw))
    else:
        return render_template("converter.html")


@app.route('/announcements')
@users.login_required
def announcements():
    return render_template("player.html", frame="announcement-text")


@app.route('/airports')
@users.login_required
def airports():
    return render_template("player.html", frame="airport-text")


@app.route('/player')
@users.login_required
def player():
    return render_template("player.html", frame="player-text")


@app.route('/dictionary')
@users.login_required
def dictionary():
    return render_template("player.html", frame="dictionary-text")


@app.route('/dictionarywithvideo')
@users.login_required
def dictionarywithvideo():
    return render_template("playervideo.html", frame="dictionary-text-video")


@app.route('/player-applet')
def playerApplet():
    return render_template("player-applet.html")


@app.route('/player-video')
def playerVideo():
    return render_template("player-video.html")


@app.route('/dictionary-text', methods=['GET', 'POST'])
def dictionaryText():
    if request.args.get("search", None):
        search = searchElements(request.args["search"])
        if search:
            return render_template("dictionary-text.html", search=search, searchTerm=request.args["search"])
        else:
            return render_template("dictionary-text.html", categories=getCategories(),
                                   searchTerm=request.args["search"])
    elif request.args.get("category", None):
        if request.args["category"] in getCategories():
            return render_template("dictionary-text.html", category=request.args["category"],
                                   elements=getElements(request.args["category"]))
        else:
            flash("Invalid Category.", "danger")
    return render_template("dictionary-text.html", categories=getCategories())


@app.route('/dictionary-text-video', methods=['GET', 'POST'])
def dictionaryTextVideo():
    if request.args.get("search", None):
        search = searchElements(request.args["search"])
        if search:
            return render_template("dictionary-text.html", search=search, searchTerm=request.args["search"], video=True)
        else:
            return render_template("dictionary-text.html", categories=getCategories(),
                                   searchTerm=request.args["search"], video=True)
    elif request.args.get("category", None):
        if request.args["category"] in getCategories():
            return render_template("dictionary-text.html", category=request.args["category"],
                                   elements=getElements(request.args["category"]), video=True)
        else:
            flash("Invalid Category.", "danger")
    return render_template("dictionary-text.html", categories=getCategories(), video=True)


@app.route('/announcement-text', methods=['GET', 'POST'])
def announcementText():
    if request.method == "POST":
        special = request.form.get("special", None)
        if special:
            announcement = f"{special}"
        else:
            announcement_type = request.form.get("Annoucements", None) if request.form.get("Annoucements",
                                                                                           None) else None
            announcement_platform = request.form.get("number", None) if request.form.get("number", None) else None
            announcement_hour = request.form.get("hour", None) if request.form.get("hour", None) else None
            announcement_minute = request.form.get("minute", None) if request.form.get("minute", None) else None
            if announcement_type is None or announcement_platform is None or announcement_hour is None or announcement_minute is None:
                flash("Kindly fill all the required data for Dynamic Announcements", "danger")
                return render_template("announcement-text.html", static_announcements=staticAnnouncements())
            else:
                announcement = f"announcement_type:{announcement_type.strip()}-announcement_platform:{announcement_platform.strip()}-announcement_hour:{announcement_hour.strip()}-announcement_minute:{announcement_minute.strip()}"
        return render_template("announcement-text.html", static_announcements=staticAnnouncements(),
                               announcement=announcement)
    else:
        return render_template("announcement-text.html", static_announcements=staticAnnouncements())


@app.route('/airport-text', methods=['GET', 'POST'])
def airportText():
    if request.method == "POST":
        special = request.form.get("special", None)
        if special:
            announcement = f"{special}"
            return render_template("airport-text.html", static_announcements=airportStaticAnnouncements(),
                                   announcement=announcement)
        else:
            if not request.form.get("announcement", None):
                flash("Please Select Announcement to Continue.", "danger")
            else:
                data = None
                with open("static/airport-dynamic.json", encoding="utf-8") as inpf:
                    data = inpf.read()
                data = json.loads(data)
                announcement = None
                for d in data:
                    if d["eng-dynamic"] == request.form["announcement"]:
                        announcement = d
                        break
                if not announcement:
                    flash("Invalid Announcement.", "danger")
                else:
                    depends = announcement["depends"]
                    for d in depends:
                        if request.form.get(d, "").strip() == "":
                            flash("Kindly fill all the required details by announcement.", "danger")
                            return render_template("airport-text.html",
                                                   static_announcements=airportStaticAnnouncements())
                    announcement = announcement["isl-dynamic"].lower()
                    for d in depends:
                        announcement = re.sub(r"\{\{\s*%s\s*\}\}" % d, request.form[d].strip(), announcement)
                    announcement = re.sub(r"[\\/]+", " ", announcement)
                    # announcement = f"dynamic-{announcement}"
                    return render_template("airport-text.html", static_announcements=airportStaticAnnouncements(),
                                           announcement=announcement)
    return render_template("airport-text.html", static_announcements=airportStaticAnnouncements())


@app.route('/player-text', methods=['GET', 'POST'])
def playerText():
    if request.method == "POST":
        rawtext = request.form['rawtext']
        for x in prereplacements:
            rawtext = rawtext.replace(x, prereplacements[x])
        raw = rawtext.split("\r\n")
        # preprocessed = [x.strip() for x in raw if x.strip()]
        partial = [x.strip() for x in raw if x.strip()]
        preprocessed = []
        for x in partial:
            preprocessed.extend(sent_tokenize(x))
        result = None

        typeof = request.form.get('submit', "ComplexToSimple")
        if typeof == "AutoDetectToISL":
            result = []
            for x in preprocessed:
                if x.strip():
                    complexResult = complexToSimple(x.strip())
                    if complexResult[1]:
                        result.append(simpleToISL(complexResult[0])[0])
                    else:
                        compoundResult = compoundToSimple(x.strip())
                        if compoundResult[1]:
                            result.append(simpleToISL(compoundResult[0])[0])
                        else:
                            result.append(simpleToISL(x.strip())[0])
        elif typeof == "CompoundToISL":
            result = [simpleToISL(compoundToSimple(x.strip())[0])[0] for x in preprocessed if x.strip()]
        elif typeof == "ComplexToISL":
            result = [simpleToISL(complexToSimple(x.strip())[0])[0] for x in preprocessed if x.strip()]
        elif typeof == "SimpleToISL":
            result = [simpleToISL(x.strip())[0] for x in preprocessed if x.strip()]
        if result:
            return render_template("player-text.html", input="\r\n".join(raw), results="\r\n".join(result), type=typeof)
        else:
            flash(f"Method {typeof} not Supported yet.", "danger")
            return render_template("player-text.html", input="\r\n".join(raw))
    else:
        return render_template("player-text.html")


@app.route("/api/v1/converter", methods=['GET', 'POST'])
def apiv1():
    response = {}
    if request.method == "POST":
        data = request.json if request.json else dict(request.form)
        if data:
            text = data.get("text", None)
            action = data.get("action", None)
            result = None
            if text and action:
                raw = text.split("\r\n") if text.find("\r\n") != -1 else text.split("\n")
                # preprocessed = [x.strip() for x in raw if x.strip()]
                partial = [x.strip() for x in raw if x.strip()]
                preprocessed = []
                for x in partial:
                    preprocessed.extend(sent_tokenize(x))
                if action == "AutoDetectToISL":
                    result = []
                    for x in preprocessed:
                        if x.strip():
                            complexResult = complexToSimple(x.strip())
                            if complexResult[1]:
                                result.append(simpleToISL(complexResult[0])[0])
                            else:
                                compoundResult = compoundToSimple(x.strip())
                                if compoundResult[1]:
                                    result.append(simpleToISL(compoundResult[0])[0])
                                else:
                                    result.append(simpleToISL(x.strip())[0])
                elif action == "ComplexToSimple":
                    result = [complexToSimple(x.strip(), debug=True)[0] for x in preprocessed if x.strip()]
                elif action == "compoundToSimple":
                    result = [compoundToSimple(x.strip(), debug=True)[0] for x in preprocessed if x.strip()]
                elif action == "CompoundToISL":
                    result = [simpleToISL(compoundToSimple(x.strip())[0])[0] for x in preprocessed if x.strip()]
                elif action == "ComplexToISL":
                    result = [simpleToISL(complexToSimple(x.strip())[0])[0] for x in preprocessed if x.strip()]
                elif action == "SimpleToISL":
                    result = [simpleToISL(x.strip())[0] for x in preprocessed if x.strip()]
                elif action == "GetSentenceType":
                    result = [getSentenceType(x.strip()) for x in preprocessed if x.strip()]

                if result:
                    response["text"] = text
                    response["action"] = action
                    response["result"] = "\n".join(result).strip()
                    response["timestamp"] = datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S")
                else:
                    response["error"] = f"The action {action} doesn't exist."
                    response["timestamp"] = datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    if not response:
        response["error"] = "Kindly use the documentation to query this API."
        response["timestamp"] = datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    res = Response(json.dumps(response))
    res.headers["Access-Control-Allow-Origin"] = "*"
    res.headers["Content-Type"] = "application/json"
    return res


@app.route('/punjabi', methods=['GET', 'POST'])
@users.login_required
def punjabihome():
    if request.method == "POST":
        rawtext = request.form['rawtext']
        raw = rawtext.split("\r\n")
        preprocessed = [x.strip() for x in raw if x.strip()]
        result = None
        result = [punjabiToISL(x.strip()) for x in preprocessed if x.strip()]
        if result:
            return render_template("punjabi.html", input="\r\n".join(raw), results="\r\n".join(result),
                                   type="punjabiToISL")
        else:
            flash(f"Error Processing Document.", "danger")
            return render_template("punjabi.html", input="\r\n".join(raw))
    else:
        return render_template("punjabi.html")


@app.route('/languages/<string:filename>')
def punjabilanguage(filename):
    return send_from_directory("static/languages", filename, as_attachment=True)


@app.route('/sigmlprovider/<string:text>')
def sigmlProvider(text):
    return providers.sigmlProvider(unquote_plus(text))


@app.route('/railwayprovider/<string:text>')
def railwayProvider(text):
    return providers.railwayProvider(unquote_plus(text))


@app.route('/airportprovider/<string:text>')
def airportProvider(text):
    return providers.airportProvider(unquote_plus(text))


@app.route('/dictionaryprovider/<string:text>')
def dictionaryProvider(text):
    return providers.dictionaryProvider(unquote_plus(text))


@app.route('/dictionarvideoyprovider/<string:text>')
def dictionaryVideoProvider(text):
    return providers.dictionaryVideoProvider(unquote_plus(text))


@app.route('/favicon.ico')
def favicon():
    return send_from_directory("static/favicon", "favicon.ico", as_attachment=True)


@app.route('/sigml', methods=['GET', 'POST'])
@users.login_required
def sigml():
    if request.method == "POST":
        rawtext = request.form['rawtext']
        result = hamNoSysToSigml(rawtext)
        return render_template("sigml.html", input=rawtext.split("\n"), results=result.split("\n"))
    else:
        return render_template("sigml.html")


if __name__ == "__main__":
    app.run()