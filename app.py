# app.py
import os
import sqlite3
from flask import Flask, render_template, request, redirect, url_for, session, send_from_directory, flash
import qrcode
from PIL import Image, ImageDraw, ImageFont

# --- CONFIGURAÇÃO ---
app = Flask(__name__)

# Lê as configurações das variáveis de ambiente do servidor
# A chave secreta é essencial para a segurança das sessões (login)
app.secret_key = os.environ.get('SECRET_KEY', 'uma-chave-padrao-para-desenvolvimento')

# Credenciais do Administrador lidas do ambiente
ADMIN_USER = os.environ.get('ADMIN_USER', 'admin')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'password123')

# Diretório para salvar os QR Codes gerados
DIRETORIO_QRCODES = 'qrcodes_gerados'
os.makedirs(DIRETORIO_QRCODES, exist_ok=True)


# --- FUNÇÕES AUXILIARES ---
def get_db_connection():
    """Cria uma conexão com o banco de dados."""
    conn = sqlite3.connect('qrcodes.db')
    conn.row_factory = sqlite3.Row
    return conn

def gerar_imagem_qrcode(qr_id: int, url_para_codificar: str):
    """
    Gera a imagem final do QR Code com o número de identificação acima.
    A imagem é dimensionada para ter aproximadamente 1cm x 1cm a 300 DPI.
    """
    # 1 cm ≈ 0.3937 polegadas. A 300 DPI, isso dá ~118 pixels.
    # Vamos usar um box_size que resulte em um QR Code próximo a este tamanho.
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=4, # Tamanho do "pixel" do QR Code
        border=2,   # Borda branca
    )
    qr.add_data(url_para_codificar)
    qr.make(fit=True)

    img_qr = qr.make_image(fill_color="black", back_color="white").convert('RGB')

    # Dimensões e criação da imagem final
    largura_qr, altura_qr = img_qr.size
    altura_numero = 40  # Espaço em pixels para o número acima
    largura_total = largura_qr
    altura_total = altura_qr + altura_numero

    img_final = Image.new('RGB', (largura_total, altura_total), 'white')
    draw = ImageDraw.Draw(img_final)

    # Adicionar o número de identificação
    try:
        # Tenta usar uma fonte padrão.
        fonte = ImageFont.truetype("arial.ttf", 30)
    except IOError:
        # Se a fonte não for encontrada, usa a padrão do Pillow.
        fonte = ImageFont.load_default()
    
    texto = str(qr_id)
    # Posição do texto (centralizado)
    pos_x = (largura_total - draw.textlength(texto, font=fonte)) / 2
    pos_y = 5 # Margem superior
    draw.text((pos_x, pos_y), texto, font=fonte, fill="black")

    # Colar o QR Code abaixo do número
    img_final.paste(img_qr, (0, altura_numero))

    # Salvar a imagem
    caminho_arquivo = os.path.join(DIRETORIO_QRCODES, f'qrcode_{qr_id}.png')
    img_final.save(caminho_arquivo)
    return caminho_arquivo

# --- ROTAS DA APLICAÇÃO ---

# Rota de Redirecionamento (Pública)
@app.route('/r/<int:qr_id>')
def redirecionar(qr_id):
    """
    Esta é a URL que o QR Code irá conter.
    Ela busca o link de destino no banco de dados e redireciona o usuário.
    """
    conn = get_db_connection()
    qr_data = conn.execute('SELECT url_destino FROM qrcodes WHERE id = ?', (qr_id,)).fetchone()
    conn.close()

    if qr_data and qr_data['url_destino']:
        return redirect(qr_data['url_destino'])
    else:
        # Mensagem de erro se o QR Code não for encontrado ou não tiver URL
        return "QR Code não encontrado ou link de destino não configurado.", 404

# Rota de Login do Administrador
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        if request.form['username'] == ADMIN_USER and request.form['password'] == ADMIN_PASSWORD:
            session['logged_in'] = True
            flash('Login realizado com sucesso!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Credenciais inválidas. Tente novamente.', 'danger')
    return render_template('login.html')

# Rota do Painel Principal (Dashboard)
@app.route('/')
@app.route('/dashboard')
def dashboard():
    if not session.get('logged_in'):
        return redirect(url_for('login'))

    conn = get_db_connection()
    qrcodes_data = conn.execute('SELECT id, url_destino FROM qrcodes ORDER BY id').fetchall()
    conn.close()
    return render_template('dashboard.html', qrcodes=qrcodes_data)

# Rota para Editar a URL de um QR Code
@app.route('/editar/<int:qr_id>', methods=['GET', 'POST'])
def editar_qr(qr_id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))

    conn = get_db_connection()
    if request.method == 'POST':
        nova_url = request.form['url_destino']
        conn.execute('UPDATE qrcodes SET url_destino = ? WHERE id = ?', (nova_url, qr_id))
        conn.commit()
        flash(f'URL do QR Code #{qr_id} atualizada com sucesso!', 'success')
        # Regera a imagem do QR Code, pois a URL de destino não muda, apenas o redirecionamento.
        # A URL no QR Code é sempre a do nosso servidor.
        return redirect(url_for('dashboard'))

    qr_data = conn.execute('SELECT id, url_destino FROM qrcodes WHERE id = ?', (qr_id,)).fetchone()
    conn.close()
    return render_template('editar.html', qr=qr_data)

# Rota para gerar e exibir a imagem do QR Code
@app.route('/gerar_imagem/<int:qr_id>')
def gerar_e_mostrar_imagem(qr_id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
        
    # A URL que será codificada no QR Code é a rota de redirecionamento do nosso próprio app
    url_do_qrcode = url_for('redirecionar', qr_id=qr_id, _external=True)
    
    gerar_imagem_qrcode(qr_id, url_do_qrcode)
    flash(f'Imagem para o QR Code #{qr_id} gerada com sucesso!', 'info')
    
    # Redireciona para uma URL onde o arquivo pode ser baixado/visualizado
    return redirect(url_for('obter_imagem_qrcode', filename=f'qrcode_{qr_id}.png'))

# Rota para servir os arquivos de imagem gerados
@app.route('/qrcodes_gerados/<filename>')
def obter_imagem_qrcode(filename):
    if not session.get('logged_in'):
        return "Acesso negado", 403
    return send_from_directory(DIRETORIO_QRCODES, filename)


# Rota de Logout
@app.route('/logout')
def logout():
    session.pop('logged_in', None)
    flash('Você foi desconectado.', 'info')
    return redirect(url_for('login'))


# --- INICIAR A APLICAÇÃO ---
if __name__ == '__main__':
    # Usar host='0.0.0.0' para tornar o servidor acessível na sua rede local.
    # Em produção, use um servidor WSGI como Gunicorn ou Waitress.
    app.run(debug=True, host='0.0.0.0', port=5000)