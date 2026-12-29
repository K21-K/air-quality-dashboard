# Data and assets

The package bundles `assets/global_air_pollution_data.csv` and
`assets/background.png`, and the repository also tracks an annotated PDF
report. The repository does not record their upstream source or separate usage
terms.

`LICENSE` dedicates the project software to the public domain. The repository
does not establish that the license covers the CSV, background image, or report.
Confirm the source and terms before redistributing those assets or derived work.

The CSV header contains whitespace around some names. The loader trims column
names before using the city and pollutant fields. Numeric AQI fields are parsed
as numbers; invalid values become missing values.

`feedback.txt` contains a request to show current city weather beside AQI data.
This repository does not currently record a weather data provider or API terms.
