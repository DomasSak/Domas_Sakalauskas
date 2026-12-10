import pandas as pd


# Reading the data from the CSV file 
df =pd.read_csv('data/raw/words.csv')

# Dropping empty rows, duplicates, removing empty spaces and converting to lowercase
df = df.dropna(subset=['word'])
df = df.drop_duplicates(subset=['word'])
df['word'] = df['word'].astype(str).str.strip().str.lower()


five = df[df['word'].str.fullmatch(r'[a-z]{5}')]

five.to_csv('data/processed/possible_answers.csv', index =False)

print (len(five), 'possible answers have been saved to possible_answers.csv')