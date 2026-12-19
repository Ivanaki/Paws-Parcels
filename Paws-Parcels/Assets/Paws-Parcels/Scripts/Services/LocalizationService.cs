using System;
using System.Collections.Generic;
using R3;
using UnityEngine.Localization;
using UnityEngine.Localization.Settings;

namespace Services
{
    public enum Tables
    {
        Menu,
        Quests,
        Locations,
        Interactables_name,
        Dialogs
    }
    
    public class LocalizationService/* : IDisposable*/
    {
        //private const string StringsTableKey = Tables.Menu.ToBinaryString();
        private const string BaseLocaleCode = "en";

        public ReadOnlyReactiveProperty<Locale> CurrentLocale => _currentLocale;
        public Locale ActiveLocale => _currentLocale.CurrentValue ?? LocalizationSettings.SelectedLocale ?? BaseLocale;
        
        public Locale BaseLocale => GetLocaleOrException(BaseLocaleCode);

        private readonly ReactiveProperty<Locale> _currentLocale = new();

#if UNITY_WEBGL && !UNITY_EDITOR
        // The settings menu needs language names in both locales. Keep the text even
        // when Localization releases its previous tables after a language switch.
        private static readonly Dictionary<(string, Tables, string), string> WebStrings = new();

        public static System.Collections.IEnumerator PreloadWebStrings(string savedLanguage)
        {
            yield return LocalizationSettings.InitializationOperation;
            var locales = LocalizationSettings.AvailableLocales;
            if (!string.IsNullOrEmpty(savedLanguage) && locales.GetLocale(savedLanguage) is Locale savedLocale)
            {
                LocalizationSettings.SelectedLocale = savedLocale;
                yield return LocalizationSettings.InitializationOperation;
            }

            foreach (var locale in locales.Locales)
            {
                foreach (Tables name in Enum.GetValues(typeof(Tables)))
                {
                    var operation = LocalizationSettings.StringDatabase.GetTableAsync(name.ToString(), locale);
                    if (!operation.IsDone)
                        yield return operation;

                    if (operation.Result == null)
                    {
                        UnityEngine.Debug.LogError($"Missing localization table {name} for {locale.Identifier.Code}");
                        continue;
                    }

                    foreach (var entry in operation.Result.Values)
                        WebStrings[(locale.Identifier.Code, name, entry.Key)] = entry.LocalizedValue;
                }
            }
        }
#endif

        public LocalizationService()
        {
            LocalizationSettings.SelectedLocaleChanged += ChangeLocate;
        }

        private void ChangeLocate(Locale locale)
        {
            _currentLocale.Value = locale;
        }
        
        public List<Locale> GetAvailableLocales()
        {
            return LocalizationSettings.AvailableLocales.Locales;
        }

        public Locale GetLocaleOrBase(string code)
        {
            try
            {
                return GetLocaleOrException(code);
            }
            catch
            {
                return BaseLocale;
            }
        }

        public Locale GetLocaleOrException(string code)
        {
            return LocalizationSettings.AvailableLocales.GetLocale(code);
        }
        
        public string GetCurrentLanguageStringOrDefault(string key, Tables tableName)
        {
            return GetLocalizedString(key, _currentLocale.CurrentValue, tableName);
        }

        public string GetLocalizedString(string key, Locale locale, Tables tableName)
        {
            if (string.IsNullOrEmpty(key))
            {
                return string.Empty;
            }
            
#if UNITY_WEBGL && !UNITY_EDITOR
            locale ??= ActiveLocale;
            return locale != null && WebStrings.TryGetValue((locale.Identifier.Code, tableName, key), out var value)
                ? value : string.Empty;
#else
            try
            {
                return LocalizationSettings.StringDatabase.GetLocalizedString(tableName.ToString(), key, locale);
            }
            catch
            {
                return string.Empty;
            }
#endif
        }

        public void SetLanguage(string code)
        {
            try
            {
                SetLanguage(GetLocaleOrException(code));
            }
            catch
            {
                SetLanguage(BaseLocale);
            }
        }

        public void SetLanguage(Locale locale)
        {
            if (locale == null)
            {
                return;
            }
            LocalizationSettings.SelectedLocale = locale;
        }

        /*public void Dispose()
        {
            _currentLocale?.Dispose();
            LocalizationSettings.SelectedLocaleChanged -= ChangeLocate;
        }*/
    }
}
