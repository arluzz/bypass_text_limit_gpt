<!--
  Bypass Text Limit GPT
  Guia prático: use o GitHub para guardar e consultar materiais extensos no ChatGPT.
-->

<div align="center">

# 🚀 Bypass Text Limit GPT

### Trabalhe com instruções e documentos extensos usando arquivos no GitHub.

<p>
  <img src="https://img.shields.io/badge/GitHub-Arquivos-181717?style=for-the-badge&logo=github" alt="GitHub">
  <img src="https://img.shields.io/badge/ChatGPT-Leitura%20e%20análise-10A37F?style=for-the-badge&logo=openai&logoColor=white" alt="ChatGPT">
  <img src="https://img.shields.io/badge/Guia-Rápido-blue?style=for-the-badge" alt="Guia rápido">
</p>

**A ideia é simples:** guarde o conteúdo em um arquivo e peça ao ChatGPT para consultar esse arquivo pela integração com o GitHub.

</div>

---

## ⚡ Comece em 3 passos

### 1. Conecte o GitHub ao ChatGPT

Na área de **Apps / Conectores** do ChatGPT, encontre o GitHub, conecte sua conta e autorize o acesso ao repositório que deseja utilizar.

> 🔒 **Atenção:** dê acesso somente aos repositórios necessários. Um repositório privado pode continuar privado; a integração precisa estar autorizada a acessá-lo.

### 2. Crie um arquivo com seu conteúdo

No GitHub, abra ou crie um repositório. Clique em **Add file → Create new file** e crie, por exemplo:

```text
instrucoes/projeto.txt
```

Cole nesse arquivo suas instruções, referências, especificações ou qualquer conteúdo que queira usar no projeto. Depois, salve com **Commit changes**.

### 3. Copie o link do arquivo e envie no ChatGPT

Para um repositório público, você pode abrir o arquivo no GitHub e clicar em **Raw** para obter o endereço direto do texto.

O formato de uma URL Raw é:

```text
https://raw.githubusercontent.com/USUARIO/REPOSITORIO/main/instrucoes/projeto.txt
```

Troque `USUARIO`, `REPOSITORIO` e o caminho pelo endereço real do seu arquivo.

---

## 💬 Simulação: como usar no ChatGPT

Veja um exemplo de como fica a conversa:

<blockquote>
  <strong>Você</strong>

  Leia e interprete o conteúdo deste arquivo do GitHub:

  `https://raw.githubusercontent.com/USUARIO/REPOSITORIO/main/instrucoes/projeto.txt`

  Leia as instruções, identifique os requisitos e me explique o que deve ser feito. Use o arquivo como referência durante esta conversa.
</blockquote>

<blockquote>
  <strong>ChatGPT</strong>

  Vou consultar o arquivo indicado, analisar o conteúdo e organizar os requisitos para trabalharmos no projeto.

  **Análise do arquivo:**
  - Identificação do objetivo principal;
  - Organização das instruções e requisitos;
  - Resumo dos pontos importantes;
  - Próximas etapas sugeridas.
</blockquote>

<blockquote>
  <strong>Você</strong>

  Agora siga as instruções do arquivo e vamos desenvolver o projeto por etapas. Consulte o documento novamente sempre que precisar confirmar algum detalhe.
</blockquote>

<sub>Exemplo ilustrativo de conversa. A leitura depende de o ChatGPT conseguir acessar o link ou o repositório pela integração conectada.</sub>

---

## 🧩 Dicas para aproveitar melhor

| Dica | Como fazer |
| --- | --- |
| Separe por assunto | Use arquivos como `frontend.txt`, `backend.txt` e `requisitos.txt`. |
| Use nomes claros | Prefira nomes que indiquem exatamente o conteúdo. |
| Atualize no GitHub | Edite o arquivo e salve um novo commit quando as instruções mudarem. |
| Peça por partes | Em documentos muito grandes, solicite a leitura de seções específicas e depois peça uma síntese. |

### 📁 Exemplo de organização

```text
meu-projeto/
├── README.md
├── instrucoes/
│   ├── projeto.txt
│   ├── requisitos.txt
│   └── referencias.txt
└── codigo/
    └── ...
```

---

## ❓ Perguntas rápidas

<details>
  <summary><strong>Funciona com repositórios privados?</strong></summary>

  Sim, desde que o GitHub esteja conectado ao ChatGPT e a integração tenha permissão para acessar o repositório. Não é necessário tornar o repositório público.
</details>

<details>
  <summary><strong>Preciso colocar todo o conteúdo no prompt?</strong></summary>

  Não. Você pode manter o conteúdo em arquivos no GitHub e indicar o arquivo que deseja consultar. O ChatGPT ainda precisa conseguir localizar e acessar esse conteúdo.
</details>

<details>
  <summary><strong>Isso remove todos os limites do ChatGPT?</strong></summary>

  Não. O método facilita o uso de materiais externos e reduz a necessidade de colar textos enormes diretamente na mensagem, mas não aumenta a janela de contexto nem elimina os limites de acesso, leitura ou processamento. Para materiais muito extensos, trabalhe por partes.
</details>

---

<div align="center">

### ⭐ Pronto! Seu conteúdo fica organizado no GitHub e pode ser consultado pelo ChatGPT.

**Projeto pessoal · [arluzz](https://github.com/arluzz)**

</div>
