from pathlib import Path
import pandas as pd
from sklearn.model_selection import train_test_split
COLUMNS = ['age','workclass','fnlwgt','education','education_num','marital_status','occupation','relationship','race','sex','capital_gain','capital_loss','hours_per_week','native_country','income']
def load(name, skip=0):
    df = pd.read_csv(Path('data/raw') / name, names=COLUMNS, skiprows=skip, skipinitialspace=True, na_values=['?'])
    df['income'] = df['income'].str.strip().str.rstrip('.').map({'<=50K':0,'>50K':1})
    assert df['income'].notna().all()
    df['income'] = df['income'].astype(int)
    return df
original = load('adult.data')
test = load('adult.test',1)
train, validation = train_test_split(original,test_size=.2,random_state=42,stratify=original['income'])
output = Path('data/processed'); output.mkdir(parents=True,exist_ok=True)
for name, df in [('train',train),('validation',validation),('test',test)]:
    df.to_csv(output / f'{name}.csv',index=False)
    print(name,len(df),df['income'].mean())
