# MongoDB Business Case Study

Exploratory data analysis of MongoDB's `sample_supplies.sales` retail dataset
for TLM 1 in the NoSQL Databases course.

The completed notebook answers all 20 assigned business questions with:

- PyMongo queries and aggregation pipelines
- tables and visualizations
- business interpretations and actionable recommendations
- an executive dashboard summarizing the main KPIs

## Repository structure

```text
.
|-- data/
|   |-- README.md
|   `-- sales.json
|-- notebooks/
|   `-- MongoDB_Business_Case_Study_Completed.ipynb
|-- reference/
|   |-- MongoDB_Business_Case_Study.ipynb
|   `-- homework_casestudy_questions.ipynb
|-- scripts/
|   `-- generate_notebook.py
|-- .gitignore
|-- README.md
`-- requirements.txt
```

## Run locally

1. Create and activate a Python virtual environment.
2. Install the dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

3. Start Jupyter:

   ```powershell
   jupyter notebook
   ```

4. Open `notebooks/MongoDB_Business_Case_Study_Completed.ipynb` and run all
   cells.

The notebook first tries `mongodb://localhost:27017`. If MongoDB is not
available, it transparently uses `mongomock` and loads the included dataset so
reviewers can reproduce every result without additional setup.

## Using a local MongoDB server

Start MongoDB on port `27017` before running the notebook. If the
`sample_supplies.sales` collection is empty, the notebook loads `data/sales.json`
automatically. Existing data is left unchanged.

## Submission checklist

- Fill in the student name and roll number in the first notebook cell.
- Run all cells and confirm there are no errors.
- Push this repository to a **public** GitHub repository.
- Check the notebook renders correctly on GitHub.
- Submit the required GitHub URL through the course Google Form only once.

## Sources

- [Assignment and sample notebook](https://github.com/Sainadh-Bahadursha/MongoDB_EDA_Case_Study)
- [MongoDB sample dataset](https://github.com/neelabalan/mongodb-sample-dataset)

