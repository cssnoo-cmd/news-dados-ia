# Skills BI Farma

Aplicativo pessoal de Claudionor para acompanhar todos os dias:

- **Farma** — inteligência de mercado e indústria farmacêutica
- **IA** — inteligência artificial aplicada a dados e BI
- **BI & Dados** — Power BI, Databricks, SQL e ferramentas da área

## Como funciona

- O app é uma página instalável (PWA) hospedada no GitHub Pages.
- Uma automação do GitHub Actions roda todo dia às 06:00 (São Paulo),
  busca notícias novas e atualiza `data/news.json`.
- No celular, abra o endereço do app no Chrome e use
  "Adicionar à tela inicial" para instalar.

## Atualizar manualmente

Na aba **Actions** do repositório, rode o workflow
"Atualizar notícias diariamente", ou localmente:

```bash
python scripts/update_news.py
```
