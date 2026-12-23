# FurFund Stories — AI Fur Good competition write-up

## The problem

Some animals wait much longer than others to find a home. A shelter may have several dogs and cats needing attention at the same time, while people who want to help do not always know what a particular animal needs. A photograph and a short, honest story can make an animal easier to notice. A clear, small request can also make it easier for someone to offer practical help.

FurFund Stories was built around a simple idea: give each animal a real story, show what help is needed, and let the supporter choose how to help without making the website a payment intermediary.

## The solution

FurFund Stories is an open-source web application for shelters, rescue groups and independent animal protectors. An organization registers, waits for approval, adds an animal, uploads an authorized photograph and writes the animal's story. The story remains the organization's own text. The platform does not invent, rewrite or automatically translate it.

The organization can describe a small, concrete need, such as food, vaccination or neutering. A supporter chooses how they want to help. The site then shows the organization's own contact or payment instructions. Any real payment or purchase happens directly between the supporter and the organization or supplier. **No money or card data passes through FurFund Stories.** The platform does not collect donations, hold balances or charge a fee.

The interface is available in English, French, Spanish, Portuguese and German. A visitor can choose a language independently of the organization's country. Country-specific information is kept separate from the interface language.

## The machine-learning component

The project includes a frozen logistic-regression model that estimates a risk signal for a longer adoption wait. The product uses 100 days as its practical reference for a long wait. The model file records its training target as PetFinder.my AdoptionSpeed categories 3 and 4, a slow-adoption proxy. This is not the same as a separately verified, exact 100-day outcome, so the displayed estimate must be treated as an experimental signal rather than a calibrated promise about a date.

The model was trained on PetFinder.my pet profiles from Malaysia. The checked-in model file records these holdout metrics:

- ROC AUC: **0.6473**
- Brier score: **0.2339**
- Log loss: **0.6605**

The comparison required for the competition is against a simple baseline and a gradient-boosting model on the same unseen holdout data. The repository does not contain confirmed holdout metrics for those two comparators or the full comparison table. They are deliberately left for confirmation rather than guessed:

| Model | Holdout ROC AUC | Brier score | Log loss |
|---|---:|---:|---:|
| Simple baseline | [NÚMERO A CONFIRMAR] | [NÚMERO A CONFIRMAR] | [NÚMERO A CONFIRMAR] |
| Logistic regression (frozen model) | 0.6473 | 0.2339 | 0.6605 |
| Gradient boosting | [NÚMERO A CONFIRMAR] | [NÚMERO A CONFIRMAR] | [NÚMERO A CONFIRMAR] |

The training sample size is **[NÚMERO A CONFIRMAR]** and the unseen holdout sample size is **[NÚMERO A CONFIRMAR]**. Copy both values and the exact split description from the private Kaggle notebook before submission. The notebook remains private until close to the competition deadline. No notebook or dataset is published by this repository change.

The application uses the existing coefficients in `app/ml/model.json`; it does not retrain the model. It only calculates an estimate when the required animal information is present. The estimate is visible only to the organization responsible for the animal, not on public animal pages. It is not a diagnosis, a cause-and-effect explanation, an adoption decision or a prediction of donations. It should not be assumed to transfer accurately from Malaysia to other countries.

## Protecting supporters

Organizations must be reviewed before their stories become public. The site displays organization details and donor warnings. Supporters are asked to check the organization's public information and confirm that the recipient name shown by their bank or payment service matches the organization. If the name is missing or different, they should not pay and should report the concern.

Reports are available to the installation operator for review. They do not trigger a payment reversal, and the platform cannot recover money. Approval on the site is a platform decision, not legal certification or a guarantee that an organization is safe. Supporters remain responsible for deciding whom to trust.

The demonstration must use fictional organizations, animals and payment details. Real supporters must never be asked to send money through a competition demo.

## Cost and reuse

The software is free and released under the MIT License. A local installation uses open-source components and can run without a paid external service. Its software cost is therefore close to zero. A public website still needs a computer or hosting plan, a domain if one is desired, backups and someone responsible for maintenance. The actual monthly hosting cost depends on the provider and traffic: **[NÚMERO A CONFIRMAR]**. Free hosting should be treated as a disposable demonstration, not as a safe place for real personal or organization data.

Another animal-protection group can download or clone the repository, install Docker, copy `.env.example` to `.env`, set a private random `SECRET_KEY`, and run `docker compose up --build`. The README contains a step-by-step guide and a Python alternative. An organization should use its own site name, its own operator account and its own secure hosting before accepting real users.

FurFund Stories is intentionally modest: real stories, clear choices, direct help, and an experimental model whose limits are stated openly.
