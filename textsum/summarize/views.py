
# Create your views here.

# summarize/views.py
from django.shortcuts import render
from django.http import JsonResponse
from .summarizer import (
    summarize_text,
    summarize_long_text,
    extract_text_from_url,
    extract_text_from_file,
    ALGORITHMS,
    ExtractionError,
)

MAX_DIRECT_CHARS = 200000  # allow very large; chunking will handle it

def summarize_view(request):
    context = {
        "algorithms": list(ALGORITHMS.keys()),
        "mode": "paste",          # paste | url | file
        "sentences": 8,           # default summary length
        "algorithm": "lsa",
        "input_text": "",
        "input_url": "",
        "result": [],
        "error": "",
    }

    if request.method == "POST":
        mode = (request.POST.get("mode") or "paste").lower()
        algorithm = (request.POST.get("algorithm") or "lsa").lower()
        try:
            sentences = int(request.POST.get("sentences") or 8)
        except ValueError:
            sentences = 8

        context["mode"] = mode
        context["algorithm"] = algorithm
        context["sentences"] = sentences

        text = ""

        try:
            if mode == "paste":
                text = (request.POST.get("text_input") or "").strip()
                context["input_text"] = text
                if not text:
                    raise ValueError("Please paste some text.")

            elif mode == "url":
                url = (request.POST.get("url_input") or "").strip()
                context["input_url"] = url
                if not url:
                    raise ValueError("Please enter an article URL.")
                text = extract_text_from_url(url)

            elif mode == "file":
                up = request.FILES.get("file_input")
                if not up:
                    raise ValueError("Please upload a file (.txt / .pdf / .docx).")
                text, _ext = extract_text_from_file(up)

            else:
                raise ValueError("Unknown mode.")

            if len(text) == 0:
                raise ValueError("No content found to summarize.")

            # Use chunking pipeline for very long inputs
            if len(text) > 6000:
                context["result"] = summarize_long_text(text, target_sentences=sentences, algorithm=algorithm)
            else:
                context["result"] = summarize_text(text, sentences=sentences, algorithm=algorithm)

            if not context["result"]:
                context["error"] = "Could not produce a summary. Try a different algorithm or more sentences."

        except ExtractionError as e:
            context["error"] = str(e)
        except Exception as e:
            context["error"] = f"{e}"

    return render(request, "summarize/index.html", context)

def health(request):
    return JsonResponse({"status": "ok"})
