import 'package:flutter/material.dart';

import 'gh_shape.dart';

/// Paleta semantica do DetoNOTE na direcao "HUD de Console".
///
/// Grafite quase preto, lima acido na acao, coral como acento. A marca
/// (lima) e a cor de acao nos dois temas; apenas os neutros e o tom legivel
/// da marca (lima escuro no claro) mudam para preservar contraste.
class GhPalette {
  const GhPalette({
    required this.background,
    required this.surface,
    required this.surfaceHigh,
    required this.border,
    required this.borderStrong,
    required this.brand,
    required this.brandDeep,
    required this.brandSoft,
    required this.onBrand,
    required this.accent,
    required this.textPrimary,
    required this.textMuted,
    required this.success,
    required this.warning,
    required this.danger,
  });

  final Color background;
  final Color surface;
  final Color surfaceHigh;
  final Color border;
  final Color borderStrong;
  final Color brand;
  final Color brandDeep;
  final Color brandSoft;
  final Color onBrand;
  final Color accent;
  final Color textPrimary;
  final Color textMuted;
  final Color success;
  final Color warning;
  final Color danger;

  /// Tema escuro (padrao do produto).
  static const GhPalette dark = GhPalette(
    background: Color(0xFF0C0E11),
    surface: Color(0xFF14181D),
    surfaceHigh: Color(0xFF1D232B),
    border: Color(0x1AFFFFFF),
    borderStrong: Color(0x33FFFFFF),
    brand: Color(0xFFC6F24E),
    brandDeep: Color(0xFF9ED01F),
    brandSoft: Color(0xFFC6F24E),
    onBrand: Color(0xFF0C0E11),
    accent: Color(0xFFFF6B4A),
    textPrimary: Color(0xFFE9EEF4),
    textMuted: Color(0xFF8792A2),
    success: Color(0xFF3DDC97),
    warning: Color(0xFFFFB020),
    danger: Color(0xFFFF4D6D),
  );

  /// Tema claro.
  ///
  /// A lima continua sendo a cor de acao (com texto escuro por cima); para
  /// texto/icone sobre fundo claro a marca vira um verde-lima escuro
  /// ([brandSoft]) que mantem a leitura.
  static const GhPalette light = GhPalette(
    background: Color(0xFFEDF0EA),
    surface: Color(0xFFFFFFFF),
    surfaceHigh: Color(0xFFE3E8DF),
    border: Color(0x210E1216),
    borderStrong: Color(0x3D0E1216),
    brand: Color(0xFFC6F24E),
    brandDeep: Color(0xFF9ED01F),
    brandSoft: Color(0xFF6B8C00),
    onBrand: Color(0xFF0C0E11),
    accent: Color(0xFFD8451F),
    textPrimary: Color(0xFF0E1216),
    textMuted: Color(0xFF5C6674),
    success: Color(0xFF15855B),
    warning: Color(0xFF9A6400),
    danger: Color(0xFFC81E45),
  );
}

/// Cores ativas do app, resolvidas conforme o tema selecionado.
///
/// O `GameHubApp` chama [apply] a cada troca de tema (dentro do builder que
/// reage ao [ThemeController]) e os widgets leem estas propriedades durante o
/// build (por isso NAO sao `const` — um `const` congelaria a cor do tema
/// antigo).
abstract final class AppColors {
  static GhPalette _palette = GhPalette.dark;

  static GhPalette get palette => _palette;

  static void apply(GhPalette palette) => _palette = palette;

  static Color get background => _palette.background;
  static Color get surface => _palette.surface;
  static Color get surfaceHigh => _palette.surfaceHigh;
  static Color get border => _palette.border;
  static Color get borderStrong => _palette.borderStrong;
  static Color get brand => _palette.brand;
  static Color get brandDeep => _palette.brandDeep;
  static Color get brandSoft => _palette.brandSoft;
  static Color get onBrand => _palette.onBrand;
  static Color get accent => _palette.accent;
  static Color get textPrimary => _palette.textPrimary;
  static Color get textMuted => _palette.textMuted;
  static Color get success => _palette.success;
  static Color get warning => _palette.warning;
  static Color get danger => _palette.danger;
}

/// Tipografia da marca.
///
/// Chakra Petch desenha a interface (angulosa, "console"); IBM Plex Mono fica
/// com rotulos, numeros e microtextos (o "readout" do HUD).
abstract final class GhFonts {
  static const String display = 'ChakraPetch';
  static const String label = 'IBMPlexMono';

  /// Estilo de rotulo em caixa alta e monoespacado, usado em secoes e selos.
  static TextStyle labelStyle({
    required Color color,
    double size = 11,
    double spacing = 1.2,
    FontWeight weight = FontWeight.w600,
  }) =>
      TextStyle(
        fontFamily: label,
        fontSize: size,
        color: color,
        letterSpacing: spacing,
        fontWeight: weight,
      );
}

abstract final class AppTheme {
  static ThemeData dark() => _build(GhPalette.dark, Brightness.dark);

  static ThemeData light() => _build(GhPalette.light, Brightness.light);

  static ThemeData _build(GhPalette palette, Brightness brightness) {
    final ColorScheme scheme = ColorScheme(
      brightness: brightness,
      primary: palette.brand,
      onPrimary: palette.onBrand,
      primaryContainer: palette.brand.withValues(alpha: 0.16),
      onPrimaryContainer: palette.brandSoft,
      secondary: palette.accent,
      onSecondary: palette.onBrand,
      secondaryContainer: palette.accent.withValues(alpha: 0.16),
      onSecondaryContainer: palette.accent,
      error: palette.danger,
      onError: palette.onBrand,
      surface: palette.surface,
      onSurface: palette.textPrimary,
      onSurfaceVariant: palette.textMuted,
      surfaceContainerHighest: palette.surfaceHigh,
      surfaceContainerHigh: palette.surfaceHigh,
      outline: palette.border,
      outlineVariant: palette.borderStrong,
      shadow: Colors.black,
      scrim: Colors.black,
      inverseSurface: palette.textPrimary,
      onInverseSurface: palette.surface,
      inversePrimary: palette.brandDeep,
    );

    final TextTheme text = _textTheme(palette);

    return ThemeData(
      useMaterial3: true,
      brightness: brightness,
      colorScheme: scheme,
      fontFamily: GhFonts.display,
      scaffoldBackgroundColor: palette.background,
      textTheme: text,
      appBarTheme: AppBarTheme(
        backgroundColor: palette.background,
        foregroundColor: palette.textPrimary,
        surfaceTintColor: Colors.transparent,
        elevation: 0,
        centerTitle: false,
        titleTextStyle: TextStyle(
          fontFamily: GhFonts.display,
          color: palette.textPrimary,
          fontSize: 18,
          fontWeight: FontWeight.w600,
          letterSpacing: 0.4,
        ),
      ),
      navigationBarTheme: NavigationBarThemeData(
        backgroundColor: palette.surface,
        surfaceTintColor: Colors.transparent,
        indicatorColor: palette.brand.withValues(alpha: 0.18),
        indicatorShape: GhShapes.small(),
        labelBehavior: NavigationDestinationLabelBehavior.alwaysShow,
        labelTextStyle: WidgetStateProperty.resolveWith(
          (Set<WidgetState> states) => TextStyle(
            fontFamily: GhFonts.label,
            fontSize: 10,
            letterSpacing: 0.8,
            fontWeight: FontWeight.w600,
            color: states.contains(WidgetState.selected)
                ? palette.textPrimary
                : palette.textMuted,
          ),
        ),
        iconTheme: WidgetStateProperty.resolveWith(
          (Set<WidgetState> states) => IconThemeData(
            size: 22,
            color: states.contains(WidgetState.selected)
                ? palette.brandSoft
                : palette.textMuted,
          ),
        ),
      ),
      cardTheme: CardThemeData(
        color: palette.surface,
        surfaceTintColor: Colors.transparent,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: GhShapes.card(border: palette.border),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          backgroundColor: palette.brand,
          foregroundColor: palette.onBrand,
          disabledBackgroundColor: palette.surfaceHigh,
          disabledForegroundColor: palette.textMuted,
          elevation: 0,
          shape: GhShapes.small(),
          padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 14),
          textStyle: _buttonText(),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: palette.textPrimary,
          side: BorderSide(color: palette.borderStrong),
          shape: GhShapes.small(border: palette.borderStrong),
          padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 14),
          textStyle: _buttonText(),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(
          foregroundColor: palette.brandSoft,
          shape: GhShapes.small(),
          textStyle: _buttonText(),
        ),
      ),
      iconButtonTheme: IconButtonThemeData(
        style: IconButton.styleFrom(
          foregroundColor: palette.textPrimary,
          shape: GhShapes.small(),
        ),
      ),
      chipTheme: ChipThemeData(
        backgroundColor: palette.surfaceHigh,
        selectedColor: palette.brand.withValues(alpha: 0.18),
        disabledColor: palette.surfaceHigh,
        side: BorderSide(color: palette.border),
        shape: GhShapes.small(border: palette.border),
        labelStyle: TextStyle(
          fontFamily: GhFonts.label,
          fontSize: 11,
          letterSpacing: 0.6,
          fontWeight: FontWeight.w500,
          color: palette.textPrimary,
        ),
        secondaryLabelStyle: TextStyle(
          fontFamily: GhFonts.label,
          fontSize: 11,
          letterSpacing: 0.6,
          fontWeight: FontWeight.w600,
          color: palette.brandSoft,
        ),
        iconTheme: IconThemeData(color: palette.textMuted, size: 16),
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: palette.surfaceHigh,
        contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
        hintStyle: TextStyle(color: palette.textMuted, fontSize: 14),
        labelStyle: TextStyle(color: palette.textMuted, fontSize: 14),
        helperStyle: TextStyle(color: palette.textMuted, fontSize: 11),
        errorStyle: TextStyle(color: palette.danger, fontSize: 11),
        border: GhShapes.field(border: palette.border),
        enabledBorder: GhShapes.field(border: palette.border),
        focusedBorder: GhShapes.field(border: palette.brand, width: 1.5),
        errorBorder: GhShapes.field(border: palette.danger),
        focusedErrorBorder: GhShapes.field(border: palette.danger, width: 1.5),
        prefixIconColor: palette.textMuted,
        suffixIconColor: palette.textMuted,
      ),
      bottomSheetTheme: BottomSheetThemeData(
        backgroundColor: palette.surface,
        surfaceTintColor: Colors.transparent,
        modalBackgroundColor: palette.surface,
        shape: GhShapes.card(border: palette.borderStrong),
      ),
      dialogTheme: DialogThemeData(
        backgroundColor: palette.surface,
        surfaceTintColor: Colors.transparent,
        shape: GhShapes.card(border: palette.borderStrong),
        titleTextStyle: TextStyle(
          fontFamily: GhFonts.display,
          fontSize: 18,
          fontWeight: FontWeight.w600,
          color: palette.textPrimary,
        ),
        contentTextStyle: TextStyle(
          fontFamily: GhFonts.display,
          fontSize: 14,
          color: palette.textMuted,
        ),
      ),
      dividerTheme: DividerThemeData(color: palette.border, thickness: 1, space: 1),
      snackBarTheme: SnackBarThemeData(
        backgroundColor: palette.surfaceHigh,
        contentTextStyle: TextStyle(
          fontFamily: GhFonts.display,
          color: palette.textPrimary,
        ),
        shape: GhShapes.small(border: palette.borderStrong),
        behavior: SnackBarBehavior.floating,
      ),
      progressIndicatorTheme: ProgressIndicatorThemeData(
        color: palette.brand,
        linearTrackColor: palette.surfaceHigh,
        circularTrackColor: palette.surfaceHigh,
      ),
      sliderTheme: SliderThemeData(
        activeTrackColor: palette.brand,
        inactiveTrackColor: palette.surfaceHigh,
        thumbColor: palette.brand,
        overlayColor: palette.brand.withValues(alpha: 0.16),
        trackHeight: 4,
      ),
      switchTheme: SwitchThemeData(
        thumbColor: WidgetStateProperty.resolveWith(
          (Set<WidgetState> states) => states.contains(WidgetState.selected)
              ? palette.onBrand
              : palette.textMuted,
        ),
        trackColor: WidgetStateProperty.resolveWith(
          (Set<WidgetState> states) => states.contains(WidgetState.selected)
              ? palette.brand
              : palette.surfaceHigh,
        ),
      ),
      listTileTheme: ListTileThemeData(
        iconColor: palette.textMuted,
        textColor: palette.textPrimary,
        shape: GhShapes.small(),
      ),
      tooltipTheme: TooltipThemeData(
        decoration: BoxDecoration(
          color: palette.surfaceHigh,
          borderRadius: BorderRadius.circular(4),
        ),
        textStyle: TextStyle(color: palette.textPrimary, fontSize: 12),
      ),
    );
  }

  static TextStyle _buttonText() => const TextStyle(
        fontFamily: GhFonts.display,
        fontSize: 14,
        fontWeight: FontWeight.w600,
        letterSpacing: 0.8,
      );

  static TextTheme _textTheme(GhPalette palette) {
    final Color fg = palette.textPrimary;
    final Color muted = palette.textMuted;

    // Interface em Chakra Petch, com titulos em caixa-alta discreta.
    TextStyle ui(double size, FontWeight weight, {Color? color, double spacing = 0}) =>
        TextStyle(
          fontFamily: GhFonts.display,
          fontSize: size,
          fontWeight: weight,
          color: color ?? fg,
          letterSpacing: spacing,
        );

    // Rotulos e numeros em monoespacado.
    TextStyle mono(double size, {Color? color, FontWeight weight = FontWeight.w500, double spacing = 0.6}) =>
        TextStyle(
          fontFamily: GhFonts.label,
          fontSize: size,
          fontWeight: weight,
          color: color ?? muted,
          letterSpacing: spacing,
        );

    return TextTheme(
      displayLarge: ui(34, FontWeight.w700, spacing: 0.5),
      displayMedium: ui(28, FontWeight.w700, spacing: 0.5),
      displaySmall: ui(24, FontWeight.w700, spacing: 0.4),
      headlineLarge: ui(22, FontWeight.w700, spacing: 0.4),
      headlineMedium: ui(20, FontWeight.w600, spacing: 0.3),
      headlineSmall: ui(18, FontWeight.w600, spacing: 0.3),
      titleLarge: ui(17, FontWeight.w600),
      titleMedium: ui(15, FontWeight.w600),
      titleSmall: ui(13, FontWeight.w600, spacing: 0.4),
      bodyLarge: ui(15, FontWeight.w400),
      bodyMedium: ui(14, FontWeight.w400),
      bodySmall: ui(12, FontWeight.w400, color: muted),
      labelLarge: mono(12, color: fg, weight: FontWeight.w600),
      labelMedium: mono(11),
      labelSmall: mono(10, spacing: 1.0),
    );
  }
}
