# FurFund Stories

**A simple place for animal-protection groups to share real stories and explain how people can help.**

FurFund Stories is an open-source project prepared for the Kaggle PetFinder.my **AI Fur Good** competition. It is designed for animal shelters, rescue groups and independent protectors anywhere in the world.

The website is a bridge, not a payment service. It never receives, holds or processes money or card details. A supporter chooses how they want to help, then contacts or pays the animal's organization directly using the details that organization provides.

> **Project status:** working competition prototype. The application, five-language interface, organization and animal pages, non-monetary support records, donor warnings and experimental adoption-wait estimate are implemented. A public production deployment and real payment processing are not part of this repository. Demo records and demo payment details are fictional.

## What the website does

- Lets animal-protection organizations and independent protectors create an account.
- Lets an organization add an animal, upload a photo and publish a story written by the organization.
- Shows public stories only from approved organizations.
- Lets a supporter choose a type of help, such as food, vaccination or neutering. The supporter arranges any real help directly with the organization.
- Includes donor warnings, organization review information and a way to report a concern.
- Offers English, French, Spanish, Portuguese and German. The interface language is separate from the organization's country. The site does not automatically translate an organization's story.
- Includes an experimental logistic-regression estimate for the organization caring for an animal. It is not shown as a fact and does not decide which animal is adopted or helped.

The model is frozen. It was trained using PetFinder.my data from Malaysia. Its recorded holdout metrics are AUC 0.6473, Brier score 0.2339 and log loss 0.6605. These figures do not prove that it works equally well in other countries. See the model limitations in [the Kaggle write-up](docs/kaggle-writeup.md).

## Try it locally

The easiest route for most people is Docker. You do not need to understand Python to run the container, but you do need Docker Desktop (Windows or macOS) or Docker Engine with the Compose plugin (Linux).

1. Install Docker Desktop or Docker Engine.
2. Download or clone this repository.
3. Open a terminal in the project folder.
4. Copy the example settings file:
   - Windows PowerShell: `Copy-Item .env.example .env`
   - macOS/Linux: `cp .env.example .env`
5. Create a private secret:
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
   If Python is not installed, use any trusted password generator to make a long random value.
6. Open `.env` in a text editor. Replace the `SECRET_KEY` placeholder with the value you created. Do not share this value or upload `.env` to GitHub.
7. Start the site:
   ```bash
   docker compose up --build
   ```
8. Open http://127.0.0.1:8000 in your browser.
9. To stop the site, press Ctrl+C in the terminal. To start it again, run `docker compose up`.

The first start builds the application image and prepares the database. Docker Compose stores the database and uploaded photos in its named volume. A local installation is for testing and learning; it is not automatically a secure public website.

### Run without Docker (Python)

Use Python 3.12 and Git. In the project folder:

**Windows PowerShell**
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

**macOS/Linux**
```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Generate a random secret as shown above and put it in `.env`. For a local non-Docker run, set `DATABASE_URL` and `UPLOAD_DIR` to folders that exist and are writable on your computer. Then run:

```bash
alembic upgrade head
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000.

## Add an animal

1. Register an organization or independent-protector account.
2. Sign in and complete the organization profile.
3. Wait for approval. A pending organization can manage its private information, but its stories are not public.
4. In the dashboard, add the animal's name, species and the facts you know.
5. Upload a real photo that you have permission to publish.
6. Write the story in your own words. Check names, dates and health information before publishing.
7. Publish the story when it is ready.

Do not invent an animal's history or use another person's photo without permission. If you use an AI-generated image or video in a demonstration, label it clearly with **IA**.

## Donor safety and money

FurFund Stories does not take donations and cannot reverse a payment. Supporters should check the organization's identity and make sure the recipient name shown by their bank or payment service matches the organization before sending money. If anything looks wrong, do not pay; use the report option on the site.

For the competition demo, use fictional organizations, animals and payment instructions only. Never ask a visitor to send real money to a demo account.

## Tests and development

Python 3.12 is used by the GitHub Actions workflow. To run the test suite locally:

```bash
python -m pip install -r requirements.txt pytest-timeout
python -m pytest --timeout=60 -v
```

GitHub Actions also builds the Docker image, checks the container's non-root user and writable storage, runs static checks and a dependency audit, and applies database migrations.

## Project documents

- [Kaggle competition write-up](docs/kaggle-writeup.md)
- [Video script (up to 3 minutes)](docs/video-script.md)
- [Kaggle delivery checklist](docs/delivery-checklist.md)
- [Security notes](docs/SECURITY.md)
- [One-page guide for organizations](docs/entity-one-page.en.md)
- [Operator guide](docs/operator-guide.en.md)
- [Trademark notice](TRADEMARK.md)

## License

The application code is licensed under the [MIT License](LICENSE). The documentation is licensed under [CC BY 4.0](LICENSE-DOCS.md). The project name and logo are covered by the separate [trademark notice](TRADEMARK.md).
