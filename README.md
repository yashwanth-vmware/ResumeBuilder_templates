# Technical Resume Builder

A local pilot app for infrastructure, cloud, and automation engineers. Choose a
template, import a PDF, Word, or TXT resume or paste the text, and add a target
job description. Answer three questions, review the draft, and download editable
Word and text-based PDF copies. Use English-language source resumes for the pilot.

## Run on Windows

Install Python 3.11 or newer, extract the ZIP, and open PowerShell in the
`ResumeBuilder` folder.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) to compare the same fictional
resume in five templates. Choose an accent color to preview it across the
gallery, select a template, and continue with **Use [name] template**. On
the next screen, choose **Load example** to try the full workflow with fictional
inputs. Demo mode uses local rules to prompt for evidence, format the existing
content, and include the answers.

At **Review & export**, use **Change template or color** to reopen the gallery.
Select **Apply [name] template** to return to your edited draft. The preview and
both download buttons use your latest layout and color choices.

## Enable live AI

Stop the app with Ctrl+C. In the same PowerShell session, enter an API key from
your OpenAI API project. The key stays in the server process environment.

```powershell
$secureKey = Read-Host "OpenAI API key" -AsSecureString
$env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new('', $secureKey).Password
.\.venv\Scripts\python.exe app.py
```

An OpenAI API project with working billing and access to the selected model is
required. The default model is `gpt-4.1-mini`. Set the `OPENAI_MODEL` environment
variable before launch to use a different model that supports Structured
Outputs. The app requires an opt-in before sending candidate inputs to the
OpenAI Responses API and requests `store: false`. The app itself writes no
resume data to disk. Review the provider's data handling before taking customer
orders. See [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
and [OpenAI API data controls](https://developers.openai.com/api/docs/guides/your-data).

On macOS/Linux, create the environment with `python3 -m venv .venv`. Use
`.venv/bin/python` in place of the Windows Python path and set the key as a shell
environment variable before starting the app. To choose another port, run
`app.py --port 8080` with the virtual environment Python.

## Run your first paid pilot

1. Offer a ₹799 job-specific resume in Word and PDF, or a ₹1,499 package
   with your technical review and one revision. Treat these as test prices.
2. Collect payment separately and ask customers to share a resume and job
   description through a channel they agree to use. Confirm they agree to AI
   processing before enabling it for their materials.
3. Run the app on your computer. Send the three questions to the customer,
   use their confirmed answers, and review claims and dates against the source.
4. Deliver both downloads and record order time, revision requests, and costs.
   Start with five paying customers to learn where the service saves time.

The app binds to localhost for an operator-run pilot. It has no accounts or
checkout. The import reads the text layer of PDFs, so a scanned resume needs
text pasted manually. Check text extraction on complex layouts before drafting.
