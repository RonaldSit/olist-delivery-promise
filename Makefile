.PHONY: all data models test analysis figures dashboard clean

all: models analysis figures dashboard

data:            ## download the Olist CSVs into data/raw
	bash scripts/fetch_data.sh

models:          ## build and test the dbt warehouse (DuckDB)
	cd dbt && dbt build --profiles-dir .

analysis:        ## statistics -> outputs/results.json + CSVs
	python analysis/run_analysis.py

figures:         ## README charts
	python analysis/make_figures.py

dashboard:       ## single-file HTML dashboard
	python dashboard/build_dashboard.py

clean:
	rm -rf warehouse/*.duckdb dbt/target dbt/logs
