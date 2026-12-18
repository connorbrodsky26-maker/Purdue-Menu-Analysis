import requests as rq
from datetime import datetime
import os

basedir = os.path.abspath(os.path.dirname(__file__))
output_file = os.path.join(basedir, 'all_purdue_menus.txt')

def fetch_detailed_purdue_menu(location):
    # API format
    today = datetime.now().strftime('%Y-%m-%d')
    url = f'https://api.hfs.purdue.edu/menus/v2/locations/{location}/{today}'

    try:
        response = rq.get(url, headers={'Accept': 'application/json'})
        response.raise_for_status()
        data = response.json()
    except rq.exceptions.RequestException:
        return f'\n--- {location} Menu for {today} ---\nData currently unavailable for this location\n'

    output = [f'\n========================================']
    output.append(f' LOCATION: {location.upper()} ({today})')
    output.append(f'========================================')

    if 'Meals' not in data or not data['Meals']:
        return '\n'.join(output + ['No meals scheduled.'])

    for meal in data['Meals']:
        output.append(f"\n{meal.get('Name', 'Unknown',).upper()}")

        for station in meal.get('Stations', []):
            output.append(f"\n --- Station: {station.get('Name', 'Unknown')} ---")

            for item in station.get('Items', []):
                item_name = item.get('Name', 'Unknown')
                item_id = item.get('ID')

                output.append(f"\n    Item: {item_name}")

                # Fetch deep-dive item details if an ID exists

                if item_id:
                    detail_url = f'https://api.hfs.purdue.edu/menus/v2/items/{item_id}'
                    try:
                        detail_res = rq.get(detail_url, headers={'Accept': 'application/json'})
                        if detail_res.status_code == 200:
                            detail_data = detail_res.json()

                            # Extract nutritional information & serving size
                            nutrients = detail_data.get('Nutrition') or detail_data.get('Nutrients') or []
                            serving_size = (detail_data.get('ServingSize') or '').strip()
                            serving_unit = (detail_data.get('ServingUnit') or '').strip()
                            if not serving_size:
                                for n in nutrients:
                                    if (n.get('Name') or '').strip().lower() == 'serving size':
                                        serving_size = str(n.get('LabelValue') or n.get('Value') or 'N/A').strip()
                                        break
                            if not serving_size:
                                serving_size = 'N/A'
                            output.append(f'      Serving Size: {serving_size} {serving_unit}'.rstrip())

                            nutr_strs = []
                            for n in nutrients:
                                name = n.get('Name')
                                if (name or '').strip().lower() == 'serving size':
                                    continue
                                value = n.get('Value') if n.get('Value') is not None else n.get('LabelValue')
                                unit = n.get('Unit') or ''
                                nutr_strs.append(f'{name}: {value} {unit}'.strip())

                            if nutr_strs:
                                output.append(f'      Nutrients -> {", ".join(nutr_strs)}')

                            # Extract Ingredients / Recipe components
                            ingredients = detail_data.get('Ingredients', 'N/A')
                            output.append(f'      Ingredients -> {ingredients}')

                    except Exception:
                        output.append(f'      Error fetching details for item ID {item_id}')

                # Allergens
                allergens = [a.get('Name') for a in item.get('Allergens', []) if a.get('Value') == True]
                if allergens:
                    output.append(f'      Allergens -> {", ".join(allergens)}')

    return '\n'.join(output)

if __name__ == '__main__':
    locations = ['Earhart', 'Ford', 'Hillenbrand', 'Wiley', 'Windsor']
    all_menus_compiled = []

    for loc in locations:
        print(f'Fetching menu for {loc}...')
        menu_text = fetch_detailed_purdue_menu(loc)
        all_menus_compiled.append(menu_text)

    output_file_path = output_file
    downloads_path = output_file_path

    final_output = '\n'.join(all_menus_compiled)

    with open(output_file_path, 'w', encoding='utf-8') as f:
        f.write(final_output)

    print(f'\nAll menus successfully compiled and saved to: {downloads_path}')