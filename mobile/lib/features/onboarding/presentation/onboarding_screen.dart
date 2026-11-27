import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/theme/gh_shape.dart';
import '../../auth/state/auth_controller.dart';
import '../../auth/state/auth_scope.dart';

/// Tutorial de primeiro acesso, exibido apenas para usuarios novos (web + app).
///
/// Pode ser reaberto pelo Perfil em modo de revisao ([onClose] preenchido):
/// nesse caso os botoes apenas fecham a tela, sem regravar o marcador.
class OnboardingScreen extends StatefulWidget {
  const OnboardingScreen({super.key, this.onClose});

  /// Definido quando a tela foi aberta para revisao a partir do Perfil.
  final VoidCallback? onClose;

  @override
  State<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends State<OnboardingScreen> {
  int _index = 0;
  bool _finishing = false;

  bool get _isReview => widget.onClose != null;

  void _goTo(int index) {
    if (index < 0 || index >= _steps(context).length) return;
    setState(() => _index = index);
  }

  Future<void> _finish({required bool skipped}) async {
    if (_isReview) {
      widget.onClose!();
      return;
    }
    if (_finishing) return;

    final AuthController auth = AuthScope.of(context);
    setState(() => _finishing = true);
    // Marca o tutorial como visto; o _AuthGate reage e abre o app.
    await auth.completeOnboarding();
  }

  List<_OnboardingStep> _steps(BuildContext context) {
    final String name = AuthScope.of(context).user?.name ?? 'Jogador';
    final String initials = AuthScope.of(context).user?.initials ?? '?';

    return <_OnboardingStep>[
      _OnboardingStep(
        icon: Icons.rocket_launch_outlined,
        title: 'O que é o DetoNOTE',
        body:
            'Sua central para organizar o que você joga: monte uma biblioteca, '
            'marque o progresso, encontre detonados e tope desafios. A mesma '
            'conta funciona no site e no app.',
        bullets: const <String>[
          'Montar sua biblioteca de jogos',
          'Atualizar o status e o progresso',
          'Encontrar onde comprar mais barato',
          'Seguir detonados passo a passo',
          'Criar desafios e fazer check-in',
          'Falar com o suporte',
        ],
      ),
      _OnboardingStep(
        icon: Icons.person_add_alt_1_outlined,
        title: 'Sua conta',
        body:
            'Você já entrou, mas vale lembrar: o cadastro é feito com nome, '
            'e-mail e uma senha de 8 caracteres ou mais. A mesma conta acompanha '
            'você no site e no app.',
        visual: _MiniCard(
          child: Row(
            children: <Widget>[
              Container(
                width: 42,
                height: 42,
                alignment: Alignment.center,
                decoration: ShapeDecoration(
                  gradient: LinearGradient(
                    colors: <Color>[AppColors.brand, AppColors.brandDeep],
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                  ),
                  shape: GhShapes.small(),
                ),
                child: Text(
                  initials,
                  style: GhFonts.labelStyle(
                    color: AppColors.onBrand,
                    size: 15,
                    weight: FontWeight.w700,
                  ),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Text(
                      name,
                      style: TextStyle(
                        color: AppColors.textPrimary,
                        fontSize: 15,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      'Biblioteca sincronizada entre site e app',
                      style: TextStyle(color: AppColors.textMuted, fontSize: 12),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
      _OnboardingStep(
        icon: Icons.videogame_asset_outlined,
        title: 'Coloque um jogo na biblioteca',
        body:
            'Abra o Catálogo, escolha um título e toque em "Adicionar à '
            'biblioteca". Ele passa a aparecer na aba Biblioteca, onde você '
            'organiza tudo.',
        visual: _MiniCard(
          child: Row(
            children: <Widget>[
              Container(width: 34, height: 46, color: AppColors.surfaceHigh),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Text(
                      'Hollow Knight',
                      style: TextStyle(
                        color: AppColors.textPrimary,
                        fontSize: 14,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    const SizedBox(height: 8),
                    const _Track(filled: 2),
                  ],
                ),
              ),
              const SizedBox(width: 10),
              const _Pill(label: 'Jogando', highlight: true),
            ],
          ),
        ),
      ),
      _OnboardingStep(
        icon: Icons.tune,
        title: 'Mude o status de um jogo',
        body:
            'Dentro da biblioteca, toque em um jogo para escolher o status e o '
            'progresso. Assim você sabe o que está jogando e o que ainda quer '
            'começar.',
        visual: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: <Widget>[
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: <Widget>[
                for (final String status in <String>[
                  'Quero jogar',
                  'Na fila',
                  'Jogando',
                  'Pausado',
                  'Concluído',
                  'Abandonado',
                ])
                  _Pill(label: status, highlight: status == 'Jogando'),
              ],
            ),
            const SizedBox(height: 16),
            const _Track(filled: 3),
            const SizedBox(height: 8),
            Text(
              'Não iniciado → Comecei → Metade → Quase lá → Zerado',
              style: TextStyle(color: AppColors.textMuted, fontSize: 11),
            ),
          ],
        ),
      ),
      _OnboardingStep(
        icon: Icons.shopping_cart_outlined,
        title: 'Compre pelo nosso link',
        body:
            'Na página de cada jogo há a seção "Onde comprar", com lojas e '
            'preços. Quando você compra por esses links de parceiros, o DetoNOTE '
            'recebe uma comissão — sem nenhum custo extra para você. É assim que '
            'o site se mantém no ar.',
        visual: _MiniCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              Row(
                children: <Widget>[
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: <Widget>[
                        Text(
                          'Steam',
                          style: TextStyle(
                            color: AppColors.textPrimary,
                            fontSize: 14,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          'Edição padrão',
                          style: TextStyle(
                            color: AppColors.textMuted,
                            fontSize: 12,
                          ),
                        ),
                      ],
                    ),
                  ),
                  Column(
                    crossAxisAlignment: CrossAxisAlignment.end,
                    children: <Widget>[
                      Text(
                        'R\$ 199,90',
                        style: GhFonts.labelStyle(
                          color: AppColors.textPrimary,
                          size: 13,
                          weight: FontWeight.w700,
                        ),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        'MELHOR PREÇO',
                        style: GhFonts.labelStyle(
                          color: AppColors.brandSoft,
                          size: 10,
                          spacing: 0.6,
                        ),
                      ),
                    ],
                  ),
                ],
              ),
              const SizedBox(height: 12),
              Container(
                alignment: Alignment.center,
                padding: const EdgeInsets.symmetric(vertical: 10),
                decoration: ShapeDecoration(
                  color: AppColors.brand,
                  shape: GhShapes.small(),
                ),
                child: Text(
                  'Comprar',
                  style: TextStyle(
                    color: AppColors.onBrand,
                    fontSize: 13,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ),
              const SizedBox(height: 10),
              Text(
                'Depois de comprar, marque "Já comprei" para registrar que o jogo é seu.',
                style: TextStyle(color: AppColors.textMuted, fontSize: 12, height: 1.4),
              ),
            ],
          ),
        ),
      ),
      _OnboardingStep(
        icon: Icons.emoji_events_outlined,
        title: 'Como funciona o desafio',
        body:
            'Em Desafios você define uma meta — como jogar um número de horas '
            'por dia ou por semana. A cada dia que joga, faz o check-in e vê a '
            'sua sequência crescer. É uma forma de manter o ritmo e zerar mais '
            'jogos.',
        visual: _MiniCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              Row(
                children: <Widget>[
                  Text(
                    'Meta semanal',
                    style: TextStyle(
                      color: AppColors.textPrimary,
                      fontSize: 14,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  const Spacer(),
                  Text(
                    '5 / 7 dias',
                    style: GhFonts.labelStyle(color: AppColors.textMuted, size: 12, spacing: 0.4),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              const _Track(filled: 5, total: 7),
              const SizedBox(height: 14),
              Container(
                alignment: Alignment.center,
                padding: const EdgeInsets.symmetric(vertical: 10),
                decoration: ShapeDecoration(
                  color: AppColors.brand,
                  shape: GhShapes.small(),
                ),
                child: Text(
                  'Fazer check-in de hoje',
                  style: TextStyle(
                    color: AppColors.onBrand,
                    fontSize: 13,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
      _OnboardingStep(
        icon: Icons.forum_outlined,
        title: 'Detonados e suporte',
        body:
            'Travou em alguma parte? Em Detonados há guias passo a passo para '
            'avançar. Não achou um jogo no Catálogo? Você pode pedir a inclusão '
            'dele pelo Suporte — basta abrir um chamado do tipo "Inclusão de jogo". '
            'O mesmo canal serve para relatar bugs e tirar dúvidas.',
        visual: Row(
          children: <Widget>[
            Expanded(
              child: _MiniCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Icon(Icons.menu_book_outlined, size: 22, color: AppColors.brandSoft),
                    const SizedBox(height: 10),
                    Text(
                      'Detonados',
                      style: TextStyle(
                        color: AppColors.textPrimary,
                        fontSize: 14,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      'Guias passo a passo',
                      style: TextStyle(color: AppColors.textMuted, fontSize: 12),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: _MiniCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Icon(Icons.support_agent_outlined, size: 22, color: AppColors.brandSoft),
                    const SizedBox(height: 10),
                    Text(
                      'Suporte',
                      style: TextStyle(
                        color: AppColors.textPrimary,
                        fontSize: 14,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      'Inclusão de jogo, bugs e dúvidas',
                      style: TextStyle(color: AppColors.textMuted, fontSize: 12),
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    ];
  }

  @override
  Widget build(BuildContext context) {
    final List<_OnboardingStep> steps = _steps(context);
    final _OnboardingStep step = steps[_index];
    final int total = steps.length;
    final bool isLast = _index == total - 1;

    return Scaffold(
      body: SafeArea(
        child: Column(
          children: <Widget>[
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 16, 20, 0),
              child: Row(
                children: <Widget>[
                  Text(
                    'TUTORIAL RÁPIDO',
                    style: GhFonts.labelStyle(color: AppColors.textMuted),
                  ),
                  const Spacer(),
                  Text(
                    'Passo ${_index + 1} de $total',
                    style: GhFonts.labelStyle(color: AppColors.textMuted),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 10),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 20),
              child: Row(
                children: <Widget>[
                  for (int i = 0; i < total; i++) ...<Widget>[
                    if (i > 0) const SizedBox(width: 6),
                    Expanded(
                      child: Container(
                        height: 4,
                        color: i <= _index ? AppColors.brand : AppColors.surfaceHigh,
                      ),
                    ),
                  ],
                ],
              ),
            ),
            Expanded(
              child: SingleChildScrollView(
                padding: const EdgeInsets.fromLTRB(20, 24, 20, 24),
                child: AnimatedSwitcher(
                  duration: const Duration(milliseconds: 180),
                  child: KeyedSubtree(
                    key: ValueKey<int>(_index),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: <Widget>[
                        Container(
                          width: 52,
                          height: 52,
                          alignment: Alignment.center,
                          decoration: ShapeDecoration(
                            gradient: LinearGradient(
                              colors: <Color>[AppColors.brand, AppColors.brandDeep],
                              begin: Alignment.topLeft,
                              end: Alignment.bottomRight,
                            ),
                            shape: GhShapes.small(),
                          ),
                          child: Icon(step.icon, color: AppColors.onBrand, size: 26),
                        ),
                        const SizedBox(height: 18),
                        Text(
                          step.title,
                          style: TextStyle(
                            color: AppColors.textPrimary,
                            fontSize: 22,
                            fontWeight: FontWeight.w700,
                            height: 1.2,
                          ),
                        ),
                        const SizedBox(height: 10),
                        Text(
                          step.body,
                          style: TextStyle(
                            color: AppColors.textMuted,
                            fontSize: 14,
                            height: 1.5,
                          ),
                        ),
                        if (step.bullets.isNotEmpty) ...<Widget>[
                          const SizedBox(height: 16),
                          for (final String bullet in step.bullets)
                            Padding(
                              padding: const EdgeInsets.only(bottom: 8),
                              child: Row(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: <Widget>[
                                  Icon(
                                    Icons.check_circle_outline,
                                    size: 17,
                                    color: AppColors.brandSoft,
                                  ),
                                  const SizedBox(width: 10),
                                  Expanded(
                                    child: Text(
                                      bullet,
                                      style: TextStyle(
                                        color: AppColors.textPrimary,
                                        fontSize: 14,
                                        height: 1.3,
                                      ),
                                    ),
                                  ),
                                ],
                              ),
                            ),
                        ],
                        if (step.visual != null) ...<Widget>[
                          const SizedBox(height: 20),
                          step.visual!,
                        ],
                      ],
                    ),
                  ),
                ),
              ),
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 0, 20, 16),
              child: Row(
                children: <Widget>[
                  TextButton(
                    onPressed: _finishing ? null : () => _finish(skipped: true),
                    child: Text(
                      _isReview ? 'Fechar' : 'Pular',
                      style: TextStyle(color: AppColors.textMuted),
                    ),
                  ),
                  const Spacer(),
                  if (_index > 0) ...<Widget>[
                    OutlinedButton(
                      onPressed: _finishing ? null : () => _goTo(_index - 1),
                      child: const Text('Voltar'),
                    ),
                    const SizedBox(width: 10),
                  ],
                  FilledButton(
                    onPressed: _finishing
                        ? null
                        : isLast
                            ? () => _finish(skipped: false)
                            : () => _goTo(_index + 1),
                    child: Text(
                      isLast
                          ? (_isReview ? 'Concluir' : 'Começar a usar')
                          : 'Avançar',
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Conteudo de um passo do tutorial.
class _OnboardingStep {
  const _OnboardingStep({
    required this.icon,
    required this.title,
    required this.body,
    this.bullets = const <String>[],
    this.visual,
  });

  final IconData icon;
  final String title;
  final String body;
  final List<String> bullets;
  final Widget? visual;
}

/// Cartao de exemplo usado nos "exemplos visuais" dos passos.
class _MiniCard extends StatelessWidget {
  const _MiniCard({required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: ShapeDecoration(
        color: AppColors.surface,
        shape: GhShapes.card(border: AppColors.border),
      ),
      child: child,
    );
  }
}

/// Trilha de progresso segmentada (ex.: 2 de 4 acesos).
class _Track extends StatelessWidget {
  const _Track({required this.filled, this.total = 4});

  final int filled;
  final int total;

  @override
  Widget build(BuildContext context) {
    return Row(
      children: <Widget>[
        for (int i = 0; i < total; i++) ...<Widget>[
          if (i > 0) const SizedBox(width: 4),
          Expanded(
            child: Container(
              height: 6,
              color: i < filled ? AppColors.brand : AppColors.surfaceHigh,
            ),
          ),
        ],
      ],
    );
  }
}

/// Selo compacto (status do jogo, filtros, etc.).
class _Pill extends StatelessWidget {
  const _Pill({required this.label, this.highlight = false});

  final String label;
  final bool highlight;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: ShapeDecoration(
        color: highlight
            ? AppColors.brand.withValues(alpha: 0.16)
            : AppColors.surfaceHigh,
        shape: GhShapes.small(
          border: highlight ? AppColors.brand : AppColors.border,
        ),
      ),
      child: Text(
        label,
        style: GhFonts.labelStyle(
          color: highlight ? AppColors.textPrimary : AppColors.textMuted,
          size: 11,
          spacing: 0.4,
          weight: FontWeight.w500,
        ),
      ),
    );
  }
}
