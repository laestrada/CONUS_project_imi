import requests
import pandas as pd
import time

state_fips_codes = {
    "ALABAMA": 1,
    "ARIZONA": 2,
    "ARKANSAS": 3,
    "CALIFORNIA": 4,
    "COLORADO": 5,
    "CONNECTICUT": 6,
    "DELAWARE": 7,
    "FLORIDA": 8,
    "GEORGIA": 9,
    "IDAHO": 10,
    "ILLINOIS": 11,
    "INDIANA": 12,
    "IOWA": 13,
    "KANSAS": 14,
    "KENTUCKY": 15,
    "LOUISIANA": 16,
    "MAINE": 17,
    "MARYLAND": 18,
    "MASSACHUSETTS": 19,
    "MICHIGAN": 20,
    "MINNESOTA": 21,
    "MISSISSIPPI": 22,
    "MISSOURI": 23,
    "MONTANA": 24,
    "NEBRASKA": 25,
    "NEVADA": 26,
    "NEW HAMPSHIRE": 27,
    "NEW JERSEY": 28,
    "NEW MEXICO": 29,
    "NEW YORK": 30,
    "NORTH CAROLINA": 31,
    "NORTH DAKOTA": 32,
    "OHIO": 33,
    "OKLAHOMA": 34,
    "OREGON": 35,
    "PENNSYLVANIA": 36,
    "RHODE ISLAND": 37,
    "SOUTH CAROLINA": 38,
    "SOUTH DAKOTA": 39,
    "TENNESSEE": 40,
    "TEXAS": 41,
    "UTAH": 42,
    "VERMONT": 43,
    "VIRGINIA": 44,
    "WASHINGTON": 45,
    "WEST VIRGINIA": 46,
    "WISCONSIN": 47,
    "WYOMING": 48,
    "ALASKA": 50,
    "HAWAII": 51,
    "US": 110,
}

def get_season(month):
    if month in [12, 1, 2]:
        return "Winter"
    elif month in [3, 4, 5]:
        return "Spring"
    elif month in [6, 7, 8]:
        return "Summer"
    else:
        return "Fall"


def get_noaa_data(state_name: str, parameter: str, start_year: int, end_year: int):
    """
    Fetch NOAA Climate at a Glance state-level seasonal data.

    Parameters:
        state_code (str): FIPS code of the state (1=Alabama, 4=California, etc.)
        parameter (str): Parameter to fetch (e.g., parameter, "precipitation")
        start_year (int): Start year of the time range
        end_year (int): End year of the time range

    Returns:
        pd.DataFrame: DataFrame with year and avg_temp
    """
    climate_codes = {
        parameter: "tavg",
        "precipitation": "pcp",
    }
    if parameter not in climate_codes:
        raise ValueError(f"Unsupported parameter: {parameter}. Supported parameters are: {list(climate_codes.keys())}")
    parameter_code = climate_codes[parameter]
    
    state_code = state_fips_codes[state_name.upper()]
    month = 0  # 0 is all months
    if state_name == "US":
        base_url = "https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/national/time-series"
    else:
        base_url = "https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/statewide/time-series"
    url = f"{base_url}/{state_code}/{parameter_code}/1/{month}/{start_year}-{end_year}.json"
    response = requests.get(url)
    if response.status_code != 200:
        raise ValueError(f"Failed to fetch data: {response.status_code}")

    json_data = response.json()
    data_dict = json_data["data"]

    # Convert to DataFrame
    df = pd.DataFrame(list(data_dict.items()), columns=["Year", parameter])
    df["Month"] = df["Year"].apply(lambda x: x[-2:])
    df["Year"] = df["Year"].apply(lambda x: x[:-2])
    df["Year"] = df["Year"].astype(int)
    df["Month"] = df["Month"].astype(int)
    df["Season"] = df["Month"].apply(get_season)

    df[parameter] = df[parameter].apply(lambda x: x["value"])
    df[parameter] = df[parameter].astype(float)
    
    # Group by Year and Season
    if parameter == "avg_temp":
        df = df.groupby(["Year", "Season"])[parameter].mean().reset_index()
        df[parameter] = df[parameter].round(1)
        df = df.pivot(index='Year', columns='Season', values='avg_temp').reset_index()
        df.columns = [
            col if col == 'Year' else f"{col}_avg_temp" for col in df.columns
        ]
    elif parameter == "precipitation":
        df = df.groupby(["Year"])[parameter].sum().reset_index()
        df[parameter] = df[parameter].round(2)

    df["State"] = state_name.upper()
    return df

start_year = 2019
end_year = 2024
for i, state in enumerate(state_fips_codes.keys()):
    if state == "US":
        continue
    temp_df_t = get_noaa_data(state_name=state, parameter="avg_temp", start_year=start_year, end_year=end_year)
    temp_df_p = get_noaa_data(state_name=state, parameter="precipitation", start_year=start_year, end_year=end_year)
    if i == 0:
        avg_temp_df = temp_df_t
        avg_precipitation_df = temp_df_p
    else:
        avg_temp_df = pd.concat([avg_temp_df, temp_df_t], ignore_index=True)
        avg_precipitation_df = pd.concat([avg_precipitation_df, temp_df_p], ignore_index=True)
    # Sleep to avoid hitting the API too quickly
    time.sleep(0.5)
# Merge the two DataFrames on Year
merged_df = pd.merge(avg_temp_df, avg_precipitation_df, on=["Year", "State"])

merged_df.to_csv("noaa_climate_data_state.csv", index=False)

# get the national data
national_df_avg_temp = get_noaa_data(state_name="US", parameter="avg_temp", start_year=start_year, end_year=end_year)
national_df_precipitation = get_noaa_data(state_name="US", parameter="precipitation", start_year=start_year, end_year=end_year)
# Merge the national data
national_df = pd.merge(national_df_avg_temp, national_df_precipitation, on=["Year", "State"])
national_df.to_csv("noaa_climate_data_national.csv", index=False)