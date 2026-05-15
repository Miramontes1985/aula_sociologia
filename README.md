# Prof Fernando Miramontes Forattini

Exemplo aos alunos da PUC de como usar Streamlit em projecao de mapa.

App Streamlit simples para visualizar os deltas municipais da planilha
`tabela_oup4.xlsx` em um mapa do Brasil.

## Como rodar

```bash
streamlit run app_sociologia_streamlit.py
```

## Arquivos usados

- `tabela_oup4.xlsx`: planilha original, usando a aba `municipios`.
- `data/br_municipios.geojson`: malha municipal simplificada do IBGE.

## Dependencias

```bash
pip install streamlit pandas plotly openpyxl
```

## Ideia metodologica

O app nao precisa de latitude e longitude. Ele usa o codigo IBGE da planilha como
chave para juntar os dados municipais com a malha geografica oficial. Depois disso,
os deltas podem ser plotados como mapa coropletico.
