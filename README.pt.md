# Catálogo

**Já tenho isto?** Um inventário só de leitura de tudo o que tens no teu servidor multimédia de casa: filmes, séries, jogos por consola, livros, BD, livros áudio e música, com uma só caixa de pesquisa.

[English](README.md)

![Ecrã inicial](docs/screenshots/home-pt.png)

O Catálogo lê as aplicações que já usas (Jellyfin, Sonarr, Radarr, RomM, Kavita, Audiobookshelf, Navidrome, Seerr) e monta uma lista única e rápida que abres no telemóvel. Antes de comprar ou descarregar alguma coisa, escreve o nome: tens um sim ou um não num segundo.

**Nunca altera nada** nos teus servidores. Só lê, e as tuas chaves de API ficam dentro do contentor.

## O que tens

- **Uma pesquisa para tudo**: «Já tenho isto?» em filmes, séries, jogos, livros e música.
- **Modo loja**: uma caixa grande e uma resposta grande, para uma loja ou uma feira da ladra.
- **Filmes e séries** em grelha de cartazes, com selos de qualidade (4K, HDR, línguas do áudio, legendado) e uma ficha.
- **Em falta**: episódios já saídos que não tens (Sonarr cruzado com o Jellyfin, porque o Sonarr muitas vezes não reconhece ficheiros) e coleções de filmes incompletas (Radarr). Marca cada um «vou comprar» ou «já tenho», partilha a lista ou imprime-a.
- **Jogos por marca, depois por consola**, com o mesmo jogo em várias regiões agrupado e a versão a guardar marcada com uma estrela.
- **Livros por biblioteca** (por exemplo uma biblioteca por língua), BD, mangás, livros áudio e os livros que tens também em livro áudio.
- **Música**: artistas e álbuns, mais os álbuns que parecem incompletos.
- **Duplicados** em todo o lado, **novidades da semana**, **o que desapareceu** (útil quando um disco falha) e **espaço** ocupado por cada secção.
- **Qualquer pasta** que queiras listar (atividades para imprimir…).
- Funciona sem rede depois de aberto, **instala-se no ecrã inicial** do telemóvel, interface em português e inglês.

| Filmes | Série | Em falta | Jogos |
|---|---|---|---|
| ![Filmes](docs/screenshots/movies.png) | ![Série](docs/screenshots/show.png) | ![Em falta](docs/screenshots/missing.png) | ![Jogos](docs/screenshots/games.png) |

<img src="docs/screenshots/mobile.jpg" alt="Modo loja num telemóvel" width="260">

O modo loja num telemóvel. Todas as capturas usam a demonstração incluída: todos os títulos e cartazes são inventados.

## Arranque rápido (Docker)

```bash
git clone https://github.com/PapaGeekLab/catalogo.git
cd catalogo
cp .env.example .env        # DEMO=true por defeito: experimenta logo
docker compose up -d
```

Abre <http://localhost:8080>. Vês o catálogo de demonstração.

Depois edita o `.env`: põe `DEMO=false`, preenche as fontes que usas e reinicia com `docker compose up -d`. A primeira construção demora de alguns segundos a alguns minutos, conforme o tamanho da tua biblioteca; a página atualiza-se sozinha.

## Fontes

Preenche só o que usas. Cada fonte é independente: se uma estiver em baixo, as outras continuam a funcionar e a lista anterior dela é mantida.

| Fonte | O que acrescenta | O que precisas |
|---|---|---|
| Jellyfin | filmes, séries, cartazes, qualidade, quem viu o quê (opcional) | URL + chave de API (Painel → Chaves de API) |
| Sonarr | episódios em falta, já saídos | URL + chave de API |
| Radarr | coleções de filmes incompletas | URL + chave de API |
| Seerr / Jellyseerr / Overseerr | pedidos em aberto | URL + chave de API |
| RomM | jogos por consola, jogos sem capa | URL + token de cliente, ou uma conta de leitura |
| Pasta de ROMs | jogos, se não usas o RomM | uma pasta com uma subpasta por consola, montada só de leitura |
| Kavita | livros, BD, mangás (um grupo por biblioteca) | URL + chave de API |
| Audiobookshelf | livros áudio | URL + token de API |
| Navidrome / Subsonic | artistas e álbuns | URL + um utilizador (sem direitos de administrador) |
| Pastas | qualquer outra pasta | `FOLDERS=Nome=/caminho`, montada só de leitura |

Todas as opções estão explicadas no [.env.example](.env.example) (em inglês). Qualquer segredo pode vir de um ficheiro (`JELLYFIN_API_KEY_FILE=/run/secrets/jellyfin`).

Usa os endereços que o **contentor** consegue alcançar: na mesma rede Docker, o nome do serviço (`http://jellyfin:8096`); senão, o endereço do anfitrião na rede de casa (`http://192.168.x.x:8096`). `localhost` dentro do contentor é o próprio contentor.

A página **Fontes** da aplicação mostra o que está ligado, quantos elementos deu cada fonte e o erro quando uma falha (nunca uma chave).

## Segurança

- **Só leitura.** Só são enviados pedidos `GET` às tuas aplicações (mais o pedido de entrada do Kavita). Nada é descarregado, renomeado, apagado nem pedido.
- **As chaves ficam no servidor.** O navegador recebe listas prontas e cartazes pequenos, nunca um endereço com uma chave.
- **Entrada opcional**: define `APP_PASSWORD` (e `APP_USERNAME`) para uma palavra-passe em toda a aplicação. Fá-lo se a aplicação for acessível de fora de casa, e põe-na atrás de HTTPS (um proxy inverso como Caddy, Traefik ou Nginx Proxy Manager).
- O contentor corre com um utilizador sem privilégios, sistema de ficheiros só de leitura, sem capacidades, limite de 256 MB, política de segurança de conteúdo estrita, e a página não faz nenhum pedido externo (sem tipos de letra, sem rastreadores, sem CDN).
- As páginas têm `noindex`. Mesmo assim, pensa bem antes de tornar o teu inventário público.

Encontraste um problema de segurança? Abre um aviso de segurança privado no GitHub em vez de um «issue» público.

## Sem Docker

Python 3.10 ou mais recente, sem dependências:

```bash
DEMO=true DATA_DIR=./data python -m catalogo          # servidor web na porta 8080
python -m catalogo --build                            # constrói uma vez e mostra o que cada fonte devolveu
```

## Dados

Tudo fica no volume `data/`: `catalog.json` (as listas), `history.json` (quando cada elemento apareceu pela primeira vez, para «chegou» e «desapareceu») e `covers/` (cartazes pequenos). Podes apagar a pasta quando quiseres: é refeita.

As marcas («vou comprar», «já tenho»), a língua escolhida e «quem está a ver» ficam só no teu navegador.

## Desenvolvimento

```bash
python -m unittest discover -s tests     # testes, sem rede
DEMO=true DATA_DIR=./data python -m catalogo
```

O código é pequeno de propósito: `catalogo/sources/` tem um ficheiro por tipo de fonte, `catalogo/builder.py` junta tudo, `catalogo/server.py` serve a aplicação, e `web/` é HTML, CSS e JavaScript simples, sem etapa de compilação. Acrescentar uma língua é um bloco em `web/i18n.js`.

Ideias e contribuições são bem-vindas. Por favor, mantém-no só de leitura.

## Licença

[MIT](LICENSE). Feito pelo PapaGeekLab.

O Catálogo não tem ligação ao Jellyfin, Sonarr, Radarr, Seerr, RomM, Kavita, Audiobookshelf nem Navidrome. Os nomes pertencem aos respetivos projetos.
