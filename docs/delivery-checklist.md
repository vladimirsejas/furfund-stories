# Kaggle delivery checklist — AI Fur Good

Competition deadline: **28 February 2027, 20:59 Brasília time**.  
Keep the Kaggle notebook private until close to the deadline. Do not publish the notebook or upload the PetFinder dataset to this GitHub repository.

## 1. Finish and verify the notebook

1. Open the private Kaggle notebook for the PetFinder.my competition.
2. Confirm that the notebook runs from top to bottom using the competition data.
3. Confirm that the training and holdout split is fixed and that no holdout rows were used to fit or tune the models.
4. Record the exact number of training rows and holdout rows. Replace **[NÚMERO A CONFIRMAR]** in `docs/kaggle-writeup.md`.
5. Run the simple baseline, the frozen logistic-regression model and gradient boosting on the same holdout set.
6. Record ROC AUC, Brier score and log loss for all three models. Replace each corresponding **[NÚMERO A CONFIRMAR]** in the write-up. Do not compare scores from different splits.
7. Explain in the notebook how the competition's AdoptionSpeed categories relate to the project's 100-day long-wait definition. The checked-in model file records AdoptionSpeed 3/4 as its training target; do not describe it as an exact 100-day label unless the notebook demonstrates that mapping.
8. Check that the notebook does not contain private credentials, personal data, or a full copy of the dataset in output cells.
9. Save the notebook privately. Do not change or retrain the frozen model in the website repository.

## 2. Prepare the Kaggle written description

1. Open `docs/kaggle-writeup.md` in this repository.
2. Replace every **[NÚMERO A CONFIRMAR]** with a value copied from the completed notebook.
3. Check that the comparison table uses the same unseen holdout rows and the same metric definitions for all three models.
4. Confirm the hosting estimate. Replace the hosting-cost **[NÚMERO A CONFIRMAR]** with the real provider/plan estimate, or state that hosting has not yet been purchased.
5. Check that the write-up stays below 1,500 words.
6. Paste the final English text into the Kaggle competition's written-description field. Keep the statement that FurFund Stories never receives or processes money.

## 3. Prepare and record the video

1. Open `docs/video-script.md`.
2. Start the website using the instructions in `README.md`.
3. Prepare fictional demo organization details, a fictional payment/help method and a new fictional animal. Do not use a real donor or payment account.
4. Capture the actual site screens: homepage, language selector, animal story, direct-help notice, organization dashboard and estimate panel.
5. For the final scene, add the new animal through the running site and record the saved animal visible in the dashboard or public story.
6. Use only photos you have permission to show. Add a visible **IA** mark to every AI-generated image or video.
7. Record English narration and readable captions. Keep the finished video at or below three minutes.
8. Watch the exported video from beginning to end. Check names, spelling, audio, screen readability and accidental exposure of secrets or personal information.
9. Upload the final video to the Kaggle competition's video field.

## 4. Final submission fields

Use the following text as a starting point; adjust only where the Kaggle form asks for a different field.

- **Project title:** `FurFund Stories`
- **Short summary:** `An open-source, five-language website that helps animal-protection groups share real animal stories and lets supporters choose practical help directly with the organization. An experimental, frozen logistic-regression model provides a limited signal about longer adoption waits.`
- **Problem:** Paste the opening “The problem” section from `docs/kaggle-writeup.md`.
- **Solution / approach:** Paste “The solution” and “The machine-learning component”.
- **Model comparison:** Paste the completed comparison table and the explanation of the unseen holdout split. Do not submit while placeholders remain.
- **Impact / responsible use:** Paste “Protecting supporters” and the final paragraph.
- **Cost / reproducibility:** Paste “Cost and reuse”, after confirming the hosting estimate.
- **Video:** Upload the final video (maximum 3 minutes).
- **Code / source:** `https://github.com/vladimirsejas/furfund-stories`
- **Notebook:** Select the private Kaggle notebook. Keep it private until close to the deadline, then make it public only if the competition rules require it and you are ready to publish.
- **AI-generated media disclosure:** State that any AI-generated image or video is visibly marked **IA**. Do not imply that generated animal imagery is a real rescue photograph.

## 5. Before clicking Submit

1. Read the current competition rules and confirm the exact submission fields and visibility requirements.
2. Confirm the title, source-code link, notebook visibility and video are correct.
3. Search the write-up and notebook outputs for **[NÚMERO A CONFIRMAR]**. There must be none in the final submission.
4. Confirm the model in the repository is unchanged.
5. Confirm no real payment credentials, private organization details or personal data are visible.
6. Submit before **28 February 2027, 20:59 Brasília time**.
7. Save the Kaggle submission confirmation and final URL.

## Remaining values that must be supplied from the private notebook or hosting plan

- Training and holdout sample sizes.
- Simple-baseline holdout metrics (ROC AUC, Brier score and log loss).
- Gradient-boosting holdout metrics (ROC AUC, Brier score and log loss).
- Hosting cost / plan estimate.
