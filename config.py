import os
from dotenv import load_dotenv

load_dotenv()

ORG     = os.getenv("AZURE_ORG")
PROJECT = os.getenv("AZURE_PROJECT")
REPO    = os.getenv("AZURE_REPO")
PAT     = os.getenv("AZURE_PAT")

# Camadas que NÃO devem conter SQL ou acesso a dados direto
CAMADAS_PROIBIDAS = [
    "Modulos",
    "Web",
    "AR.Forms",
    "AR.Controlador",    
    "Configurador",
    "Integracao",
    "IntegracaoCartorio",
    "AR.Dominio",
]

# Camadas permitidas para acesso a dados
CAMADAS_PERMITIDAS = [
    "AR.Negocio",
    "AR.Comum",    
    "Componentes",
]

# Padrões que indicam acesso a dados indevido
PADROES_SQL = [
    r"INSERT\s+INTO",
    r"UPDATE\s+\w+\s+SET",
    r"DELETE\s+FROM",
    r"ALTER\s+TABLE",
    r"DROP\s+TABLE",
    r"SELECT\s+.+\s+FROM",
    r"SqlCommand",
    r"OdbcCommand",        
    r"DbContext",       
    r"LoadFromRecordset",
    r"funIntegracaoExecutaSQL",
    r"supExecutaSQL",
    r"LoadFromSQL",
    r"supExisteSQL",
    r"supConsultaSQL",
    r"supRetornaDataSQL",
    r"supValorSQL",

]

# Extensões analisadas
EXTENSOES_VALIDAS = (".vb", ".cs", ".aspx", ".ascx")

# Mapeamento de filtro de diff para a API do Azure DevOps
# edit  = arquivo modificado
# add   = arquivo adicionado
DIFF_FILTER_MAP = {
    "Adicionados"  : ["add"],
    "Alterados"    : ["edit"],
    "Ambos"        : ["add", "edit"],
}