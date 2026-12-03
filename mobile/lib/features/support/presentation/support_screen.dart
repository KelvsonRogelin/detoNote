import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';

import '../../../core/config/app_config.dart';
import '../../../core/models/support.dart';
import '../../../core/network/api_exception.dart';
import '../../../core/network/api_scope.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/gh_shape.dart';
import '../../../shared/widgets/empty_state.dart';
import '../../../shared/widgets/gh_text_field.dart';
import '../data/support_repository.dart';

/// Limite do anexo aceito pela API (5 MB).
const int _maxAttachmentBytes = 5 * 1024 * 1024;

/// Tela de Suporte: abre um chamado (bug, inclusao de jogo ou duvidas) e lista
/// os chamados ja enviados pelo jogador.
class SupportScreen extends StatefulWidget {
  const SupportScreen({
    super.key,
    this.initialType = SupportType.bug,
    this.initialSubject = '',
    this.initialMessage = '',
  });

  /// Tipo ja selecionado ao abrir (vem do atalho escolhido no Perfil).
  final SupportType initialType;
  final String initialSubject;
  final String initialMessage;

  @override
  State<SupportScreen> createState() => _SupportScreenState();
}

class _SupportScreenState extends State<SupportScreen> {
  final TextEditingController _subject = TextEditingController();
  final TextEditingController _message = TextEditingController();

  SupportRepository? _repository;
  late SupportType _type = widget.initialType;
  bool _started = false;

  /// Imagem escolhida para anexar (apenas em "Relatar bug").
  XFile? _attachment;

  @override
  void initState() {
    super.initState();
    _subject.text = widget.initialSubject;
    _message.text = widget.initialMessage;
  }

  List<SupportTicket> _tickets = const <SupportTicket>[];
  bool _loadingList = true;
  bool _sending = false;
  String? _error;
  String? _listError;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _repository ??= SupportRepository(ApiScope.of(context));
    if (!_started) {
      _started = true;
      _loadTickets();
    }
  }

  @override
  void dispose() {
    _subject.dispose();
    _message.dispose();
    super.dispose();
  }

  /// Dica do campo "Assunto" conforme o tipo escolhido.
  String get _subjectHint {
    switch (_type) {
      case SupportType.bug:
        return 'Ex.: Erro ao adicionar jogo à biblioteca';
      case SupportType.gameRequest:
        return 'Ex.: Incluir o jogo Celeste';
      case SupportType.question:
        return 'Ex.: Dúvida sobre o progresso salvo';
    }
  }

  Future<void> _loadTickets() async {
    setState(() {
      _loadingList = true;
      _listError = null;
    });
    try {
      final List<SupportTicket> tickets = await _repository!.listMine();
      if (!mounted) return;
      setState(() {
        _tickets = tickets;
        _loadingList = false;
      });
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() {
        _listError = error.message;
        _loadingList = false;
      });
    }
  }

  /// Abre a galeria para escolher a imagem que ilustra o bug.
  Future<void> _pickAttachment() async {
    try {
      final XFile? picked = await ImagePicker().pickImage(
        source: ImageSource.gallery,
        maxWidth: 1920,
        imageQuality: 85,
      );
      if (picked == null || !mounted) return;
      setState(() {
        _attachment = picked;
        _error = null;
      });
    } catch (_) {
      if (!mounted) return;
      setState(
        () => _error = 'Não foi possível abrir a galeria neste dispositivo.',
      );
    }
  }

  Future<void> _submit() async {
    final String subject = _subject.text.trim();
    final String message = _message.text.trim();

    if (subject.length < 3) {
      setState(
        () => _error = 'Descreva o assunto com pelo menos 3 caracteres.',
      );
      return;
    }
    if (message.length < 10) {
      setState(
        () => _error = 'Detalhe sua solicitação com pelo menos 10 caracteres.',
      );
      return;
    }

    Uint8List? attachment;
    if (_type == SupportType.bug && _attachment != null) {
      try {
        attachment = await _attachment!.readAsBytes();
      } catch (_) {
        setState(() => _error = 'Não foi possível ler a imagem escolhida.');
        return;
      }
      if (attachment.length > _maxAttachmentBytes) {
        setState(() => _error = 'A imagem deve ter no máximo 5 MB.');
        return;
      }
    }

    setState(() {
      _sending = true;
      _error = null;
    });
    try {
      await _repository!.submit(
        type: _type,
        subject: subject,
        message: message,
        attachment: attachment,
        attachmentName: attachment == null ? null : _attachment?.name,
      );
      if (!mounted) return;
      _subject.clear();
      _message.clear();
      setState(() {
        _sending = false;
        _attachment = null;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Chamado enviado. Nossa equipe vai analisar em breve.'),
        ),
      );
      await _loadTickets();
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() {
        _sending = false;
        _error = error.message;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Suporte')),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(20, 8, 20, 24),
        children: <Widget>[
          Text(
            'Relate um problema, peça a inclusão de um jogo ou mande sua '
            'dúvida/sugestão. Acompanhe abaixo o andamento dos seus chamados.',
            style: TextStyle(
              color: AppColors.textMuted,
              fontSize: 13,
              height: 1.4,
            ),
          ),
          const SizedBox(height: 20),
          Text(
            'TIPO DE SOLICITAÇÃO',
            style: GhFonts.labelStyle(color: AppColors.textMuted),
          ),
          const SizedBox(height: 8),
          IntrinsicHeight(
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: <Widget>[
                for (
                  int index = 0;
                  index < SupportType.values.length;
                  index++
                ) ...<Widget>[
                  if (index > 0) const SizedBox(width: 8),
                  Expanded(
                    child: _TypeOption(
                      type: SupportType.values[index],
                      selected: _type == SupportType.values[index],
                      onTap: _sending
                          ? null
                          : () => setState(
                              () => _type = SupportType.values[index],
                            ),
                    ),
                  ),
                ],
              ],
            ),
          ),
          const SizedBox(height: 20),
          GhTextField(
            label: 'Assunto',
            hint: _subjectHint,
            controller: _subject,
            enabled: !_sending,
            textInputAction: TextInputAction.next,
          ),
          const SizedBox(height: 16),
          _MessageField(controller: _message, enabled: !_sending),
          if (_type == SupportType.bug) ...<Widget>[
            const SizedBox(height: 16),
            _AttachmentPicker(
              fileName: _attachment?.name,
              enabled: !_sending,
              onPick: _pickAttachment,
              onRemove: () => setState(() => _attachment = null),
            ),
          ],
          if (_error != null) ...<Widget>[
            const SizedBox(height: 14),
            _Banner(message: _error!, color: AppColors.danger),
          ],
          const SizedBox(height: 18),
          SizedBox(
            height: 48,
            child: FilledButton(
              onPressed: _sending ? null : _submit,
              style: FilledButton.styleFrom(
                backgroundColor: AppColors.brand,
                foregroundColor: AppColors.onBrand,
                shape: GhShapes.small(),
              ),
              child: _sending
                  ? SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(
                        strokeWidth: 2,
                        color: AppColors.onBrand,
                      ),
                    )
                  : const Text('Enviar chamado'),
            ),
          ),
          const SizedBox(height: 28),
          Text(
            'MEUS CHAMADOS',
            style: GhFonts.labelStyle(color: AppColors.textMuted),
          ),
          const SizedBox(height: 10),
          _TicketList(
            tickets: _tickets,
            loading: _loadingList,
            error: _listError,
            onRetry: _loadTickets,
          ),
        ],
      ),
    );
  }
}

/// Opcao de tipo de chamado (bug / inclusao de jogo).
class _TypeOption extends StatelessWidget {
  const _TypeOption({required this.type, required this.selected, this.onTap});

  final SupportType type;
  final bool selected;
  final VoidCallback? onTap;

  IconData get _icon {
    switch (type) {
      case SupportType.bug:
        return Icons.bug_report_outlined;
      case SupportType.gameRequest:
        return Icons.add_circle_outline;
      case SupportType.question:
        return Icons.lightbulb_outline;
    }
  }

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      behavior: HitTestBehavior.opaque,
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 12),
        decoration: ShapeDecoration(
          color: selected
              ? AppColors.brand.withValues(alpha: 0.16)
              : AppColors.surface,
          shape: GhShapes.small(
            border: selected ? AppColors.brand : AppColors.border,
          ),
        ),
        child: Column(
          children: <Widget>[
            Icon(
              _icon,
              size: 18,
              color: selected ? AppColors.brandSoft : AppColors.textMuted,
            ),
            const SizedBox(height: 6),
            Text(
              type.label,
              textAlign: TextAlign.center,
              style: TextStyle(
                color: selected ? AppColors.textPrimary : AppColors.textMuted,
                fontSize: 12,
                fontWeight: FontWeight.w600,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Campo de descricao do chamado (multilinha).
class _MessageField extends StatelessWidget {
  const _MessageField({required this.controller, required this.enabled});

  final TextEditingController controller;
  final bool enabled;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: <Widget>[
        Text(
          'DESCRIÇÃO',
          style: GhFonts.labelStyle(color: AppColors.textMuted),
        ),
        const SizedBox(height: 6),
        TextField(
          controller: controller,
          enabled: enabled,
          maxLines: 6,
          maxLength: 4000,
          keyboardType: TextInputType.multiline,
          textInputAction: TextInputAction.newline,
          style: TextStyle(color: AppColors.textPrimary, fontSize: 14),
          cursorColor: AppColors.brandSoft,
          decoration: InputDecoration(
            hintText:
                'Conte os detalhes: o que aconteceu, onde e em qual dispositivo.',
            counterStyle: TextStyle(color: AppColors.textMuted, fontSize: 11),
            enabledBorder: GhShapes.field(border: AppColors.border),
            focusedBorder: GhShapes.field(border: AppColors.brand, width: 1.5),
            disabledBorder: GhShapes.field(border: AppColors.border),
          ),
        ),
      ],
    );
  }
}

/// Seletor do print que ilustra o bug (opcional, apenas em "Relatar bug").
class _AttachmentPicker extends StatelessWidget {
  const _AttachmentPicker({
    required this.fileName,
    required this.enabled,
    required this.onPick,
    required this.onRemove,
  });

  final String? fileName;
  final bool enabled;
  final VoidCallback onPick;
  final VoidCallback onRemove;

  @override
  Widget build(BuildContext context) {
    final bool hasFile = fileName != null;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: <Widget>[
        Text(
          'IMAGEM DO PROBLEMA',
          style: GhFonts.labelStyle(color: AppColors.textMuted),
        ),
        const SizedBox(height: 6),
        GestureDetector(
          onTap: enabled ? onPick : null,
          behavior: HitTestBehavior.opaque,
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
            decoration: ShapeDecoration(
              color: AppColors.surface,
              shape: GhShapes.small(
                border: hasFile ? AppColors.brand : AppColors.border,
              ),
            ),
            child: Row(
              children: <Widget>[
                Icon(
                  hasFile
                      ? Icons.image_outlined
                      : Icons.add_photo_alternate_outlined,
                  size: 18,
                  color: hasFile ? AppColors.brandSoft : AppColors.textMuted,
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    hasFile
                        ? fileName!
                        : 'Escolher imagem da galeria (opcional)',
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      color: hasFile
                          ? AppColors.textPrimary
                          : AppColors.textMuted,
                      fontSize: 13,
                    ),
                  ),
                ),
                if (hasFile)
                  IconButton(
                    onPressed: enabled ? onRemove : null,
                    tooltip: 'Remover imagem',
                    icon: Icon(
                      Icons.close,
                      size: 18,
                      color: AppColors.textMuted,
                    ),
                    padding: EdgeInsets.zero,
                    constraints: const BoxConstraints(),
                  ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 6),
        Text(
          'Anexe um print da tela (JPG, PNG ou WebP, até 5 MB).',
          style: TextStyle(color: AppColors.textMuted, fontSize: 11),
        ),
      ],
    );
  }
}

/// Lista os chamados do jogador com selo de status.
class _TicketList extends StatelessWidget {
  const _TicketList({
    required this.tickets,
    required this.loading,
    required this.error,
    required this.onRetry,
  });

  final List<SupportTicket> tickets;
  final bool loading;
  final String? error;
  final Future<void> Function() onRetry;

  @override
  Widget build(BuildContext context) {
    if (loading && tickets.isEmpty) {
      return const Padding(
        padding: EdgeInsets.symmetric(vertical: 24),
        child: Center(child: CircularProgressIndicator()),
      );
    }
    if (error != null && tickets.isEmpty) {
      return EmptyState(
        icon: Icons.cloud_off_outlined,
        title: 'Não foi possível carregar seus chamados',
        message: error,
        action: FilledButton.icon(
          onPressed: onRetry,
          icon: const Icon(Icons.refresh, size: 18),
          label: const Text('Tentar novamente'),
        ),
      );
    }
    if (tickets.isEmpty) {
      return EmptyState(
        icon: Icons.support_agent_outlined,
        title: 'Nenhum chamado ainda',
        message:
            'Use o formulário acima para relatar um bug, pedir a inclusão de '
            'um jogo ou mandar sua dúvida.',
      );
    }

    return Column(
      children: <Widget>[
        for (final SupportTicket ticket in tickets)
          Padding(
            padding: const EdgeInsets.only(bottom: 10),
            child: _TicketCard(ticket: ticket),
          ),
      ],
    );
  }
}

class _TicketCard extends StatelessWidget {
  const _TicketCard({required this.ticket});

  final SupportTicket ticket;

  Color get _statusColor {
    switch (ticket.status) {
      case SupportStatus.open:
        return AppColors.brandSoft;
      case SupportStatus.inReview:
        return AppColors.warning;
      case SupportStatus.inProgress:
        return AppColors.accent;
      case SupportStatus.resolved:
        return AppColors.success;
      case SupportStatus.closed:
        return AppColors.textMuted;
    }
  }

  @override
  Widget build(BuildContext context) {
    final String created = ticket.createdLabel;

    return Container(
      padding: const EdgeInsets.all(14),
      decoration: ShapeDecoration(
        color: AppColors.surface,
        shape: GhShapes.card(border: AppColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              Expanded(
                child: Text(
                  ticket.type.label.toUpperCase(),
                  style: GhFonts.labelStyle(
                    color: AppColors.textMuted,
                    size: 10,
                  ),
                ),
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                decoration: ShapeDecoration(
                  color: _statusColor.withValues(alpha: 0.16),
                  shape: GhShapes.small(
                    border: _statusColor.withValues(alpha: 0.5),
                  ),
                ),
                child: Text(
                  ticket.status.label.toUpperCase(),
                  style: GhFonts.labelStyle(
                    color: _statusColor,
                    size: 9,
                    spacing: 0.8,
                    weight: FontWeight.w700,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          Text(
            ticket.subject,
            style: TextStyle(
              color: AppColors.textPrimary,
              fontSize: 14,
              fontWeight: FontWeight.w600,
            ),
          ),
          const SizedBox(height: 4),
          Text(
            ticket.message,
            style: TextStyle(
              color: AppColors.textMuted,
              fontSize: 13,
              height: 1.35,
            ),
          ),
          if (ticket.attachmentUrl != null) ...<Widget>[
            const SizedBox(height: 10),
            Container(
              decoration: ShapeDecoration(shape: GhShapes.small()),
              clipBehavior: Clip.antiAlias,
              child: Image.network(
                AppConfig.resolveMediaUrl(ticket.attachmentUrl!),
                width: double.infinity,
                height: 160,
                fit: BoxFit.cover,
                errorBuilder: (_, _, _) => const SizedBox.shrink(),
              ),
            ),
          ],
          if (created.isNotEmpty) ...<Widget>[
            const SizedBox(height: 8),
            Text(
              'Enviado em $created',
              style: TextStyle(color: AppColors.textMuted, fontSize: 11),
            ),
          ],
        ],
      ),
    );
  }
}

/// Faixa de aviso (erro) acima do botao de envio.
class _Banner extends StatelessWidget {
  const _Banner({required this.message, required this.color});

  final String message;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
      decoration: ShapeDecoration(
        color: color.withValues(alpha: 0.12),
        shape: GhShapes.small(border: color.withValues(alpha: 0.4)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Icon(Icons.error_outline, color: color, size: 18),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              message,
              style: TextStyle(color: color, fontSize: 13, height: 1.3),
            ),
          ),
        ],
      ),
    );
  }
}
