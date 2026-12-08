### 2. `docs/equipo10/manual_usuario.md`

```markdown
# Manual de Usuario — Módulo Chatbots (Equipo 10)

## 1. Inicio y vinculación de cuenta
1. Abre el bot de Telegram configurado para el sistema.
2. Envía el comando `/start` para iniciar la interacción y recibir las instrucciones iniciales.
3. Sigue el flujo de vinculación con tu código de acceso para asociar tu usuario de Telegram con tu cuenta en la plataforma.

## 2. Comandos principales
- `/start`: Inicia la conversación con el bot y muestra el mensaje de bienvenida/ayuda.
- `/caso <folio>`: Consulta la información de un caso a partir de su folio (acepta variaciones de formato/mayúsculas/espacios y normaliza el folio).
- `/resumen <folio>`: Solicita el resumen del caso indicado.
- `/miscasos`: Lista los casos asignados/vinculados disponibles para el usuario.
- Comando de desvinculación: Permite desvincular la cuenta y bloquea consultas posteriores hasta volver a vincular.

## 3. Comportamiento ante errores y tiempos de espera
- Si el código de vinculación es inválido, no tiene solicitud previa, expiró o superó el límite de intentos, el bot rechaza o revoca el proceso e informa al usuario.
- Si el usuario intenta consultar sin tener la cuenta vinculada o tras desvincularse, el bot bloquea la consulta.
- Si el servicio externo o API no responde o presenta falla/timeout, el bot responde con un mensaje amable indicando que no fue posible completar la consulta en ese momento.

## 4. Alcance y limitaciones de la PoC
- Esta versión corresponde a una **Prueba de Concepto (PoC)** que puede operar con datos simulados/mock o en memoria para demostración y pruebas.
- La consulta delegada completa con **Equipo 4** y la validación integral de autenticación/JWT quedan sujetas a los avances y homologación pendientes del **Equipo 2**.