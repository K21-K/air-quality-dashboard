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

## Current weather

The app loads current weather from the Open-Meteo geocoding and forecast APIs
when a city chart opens. It resolves the selected city together with its
country and only uses a unique exact match. Weather is current context; the AQI
CSV has no observation timestamp or coordinates, so the two data sources are
not time-aligned. Open-Meteo describes current conditions as weather-model data
with 15-minute resolution.

Weather fields shown in the app are temperature, apparent temperature,
relative humidity, weather condition, and wind speed. Weather is displayed only
in the interactive app and is not added to PDF, Markdown, or PNG exports.

Open-Meteo's free API is for non-commercial use. Open-Meteo weather data is
licensed under CC BY 4.0; the app displays a linked “Weather data by
Open-Meteo.com” attribution next to the chart. Review the current terms before
using the app commercially or redistributing weather data:

- [Open-Meteo API documentation](https://open-meteo.com/en/docs)
- [Open-Meteo geocoding API](https://open-meteo.com/en/docs/geocoding-api)
- [Open-Meteo terms and attribution](https://open-meteo.com/en/terms)
