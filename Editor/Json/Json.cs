using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace DevinHarness.EditorTools.Json
{
    /// <summary>
    /// Minimal JSON/JSONC value model with source-order preservation.
    /// Supports comments (// and /* */) and trailing commas on parse.
    /// </summary>
    public sealed class JsonValue
    {
        public enum Kind { Null, Bool, Number, String, Array, Object }

        public Kind Type { get; private set; }
        public bool BoolValue { get; private set; }
        public double NumberValue { get; private set; }
        public string StringValue { get; private set; }
        public List<JsonValue> ArrayItems { get; } = new List<JsonValue>();
        public List<KeyValuePair<string, JsonValue>> ObjectItems { get; } = new List<KeyValuePair<string, JsonValue>>();

        public static JsonValue Null() { return new JsonValue { Type = Kind.Null }; }
        public static JsonValue FromBool(bool v) { return new JsonValue { Type = Kind.Bool, BoolValue = v }; }
        public static JsonValue FromNumber(double v) { return new JsonValue { Type = Kind.Number, NumberValue = v }; }
        public static JsonValue FromString(string v) { return new JsonValue { Type = Kind.String, StringValue = v }; }
        public static JsonValue NewArray() { return new JsonValue { Type = Kind.Array }; }
        public static JsonValue NewObject() { return new JsonValue { Type = Kind.Object }; }

        public JsonValue this[string key]
        {
            get
            {
                if (Type != Kind.Object) return null;
                for (int i = 0; i < ObjectItems.Count; i++)
                {
                    if (ObjectItems[i].Key == key) return ObjectItems[i].Value;
                }
                return null;
            }
        }

        public void Set(string key, JsonValue value)
        {
            if (Type != Kind.Object) return;
            for (int i = 0; i < ObjectItems.Count; i++)
            {
                if (ObjectItems[i].Key == key)
                {
                    ObjectItems[i] = new KeyValuePair<string, JsonValue>(key, value);
                    return;
                }
            }
            ObjectItems.Add(new KeyValuePair<string, JsonValue>(key, value));
        }

        public void Remove(string key)
        {
            if (Type != Kind.Object) return;
            for (int i = ObjectItems.Count - 1; i >= 0; i--)
            {
                if (ObjectItems[i].Key == key) ObjectItems.RemoveAt(i);
            }
        }

        public void WriteTo(StringBuilder sb)
        {
            switch (Type)
            {
                case Kind.Null: sb.Append("null"); break;
                case Kind.Bool: sb.Append(BoolValue ? "true" : "false"); break;
                case Kind.Number:
                    sb.Append(NumberValue == System.Math.Floor(NumberValue) &&
                              System.Math.Abs(NumberValue) < 1e15
                        ? NumberValue.ToString("0", CultureInfo.InvariantCulture)
                        : NumberValue.ToString("G17", CultureInfo.InvariantCulture));
                    break;
                case Kind.String: WriteString(sb, StringValue); break;
                case Kind.Array:
                    sb.Append('[');
                    for (int i = 0; i < ArrayItems.Count; i++)
                    {
                        if (i > 0) sb.Append(',');
                        ArrayItems[i].WriteTo(sb);
                    }
                    sb.Append(']');
                    break;
                case Kind.Object:
                    sb.Append('{');
                    for (int i = 0; i < ObjectItems.Count; i++)
                    {
                        if (i > 0) sb.Append(',');
                        WriteString(sb, ObjectItems[i].Key);
                        sb.Append(':');
                        ObjectItems[i].Value.WriteTo(sb);
                    }
                    sb.Append('}');
                    break;
            }
        }

        public override string ToString()
        {
            var sb = new StringBuilder();
            WriteTo(sb);
            return sb.ToString();
        }

        internal static void WriteString(StringBuilder sb, string s)
        {
            sb.Append('"');
            if (s != null)
            {
                foreach (char c in s)
                {
                    switch (c)
                    {
                        case '"': sb.Append("\\\""); break;
                        case '\\': sb.Append("\\\\"); break;
                        case '\b': sb.Append("\\b"); break;
                        case '\f': sb.Append("\\f"); break;
                        case '\n': sb.Append("\\n"); break;
                        case '\r': sb.Append("\\r"); break;
                        case '\t': sb.Append("\\t"); break;
                        default:
                            if (c < 0x20) sb.Append("\\u").Append(((int)c).ToString("x4"));
                            else sb.Append(c);
                            break;
                    }
                }
            }
            sb.Append('"');
        }
    }

    /// <summary>Recursive-descent JSONC parser (comments + trailing commas).</summary>
    public static class JsonParser
    {
        public static JsonValue Parse(string text)
        {
            int pos = 0;
            var value = ParseValue(text, ref pos);
            SkipTrivia(text, ref pos);
            return value;
        }

        private static void SkipTrivia(string s, ref int pos)
        {
            while (pos < s.Length)
            {
                char c = s[pos];
                if (char.IsWhiteSpace(c)) { pos++; continue; }
                if (c == '/' && pos + 1 < s.Length && s[pos + 1] == '/')
                {
                    pos += 2;
                    while (pos < s.Length && s[pos] != '\n') pos++;
                    continue;
                }
                if (c == '/' && pos + 1 < s.Length && s[pos + 1] == '*')
                {
                    pos += 2;
                    while (pos + 1 < s.Length && !(s[pos] == '*' && s[pos + 1] == '/')) pos++;
                    pos = System.Math.Min(pos + 2, s.Length);
                    continue;
                }
                break;
            }
        }

        private static JsonValue ParseValue(string s, ref int pos)
        {
            SkipTrivia(s, ref pos);
            if (pos >= s.Length) return JsonValue.Null();
            char c = s[pos];
            switch (c)
            {
                case '{': return ParseObject(s, ref pos);
                case '[': return ParseArray(s, ref pos);
                case '"': return JsonValue.FromString(ParseString(s, ref pos));
                case 't': Expect(s, ref pos, "true"); return JsonValue.FromBool(true);
                case 'f': Expect(s, ref pos, "false"); return JsonValue.FromBool(false);
                case 'n': Expect(s, ref pos, "null"); return JsonValue.Null();
                default: return JsonValue.FromNumber(ParseNumber(s, ref pos));
            }
        }

        private static void Expect(string s, ref int pos, string word)
        {
            if (pos + word.Length > s.Length ||
                string.Compare(s, pos, word, 0, word.Length) != 0)
            {
                throw new System.FormatException("Invalid JSON literal");
            }
            pos += word.Length;
        }

        private static JsonValue ParseObject(string s, ref int pos)
        {
            var obj = JsonValue.NewObject();
            pos++; // {
            while (true)
            {
                SkipTrivia(s, ref pos);
                if (pos >= s.Length) throw new System.FormatException("Unexpected end of JSON object");
                if (s[pos] == '}') { pos++; break; }
                if (s[pos] == ',') { pos++; continue; }
                if (s[pos] != '"') throw new System.FormatException("Expected object key");
                string key = ParseString(s, ref pos);
                SkipTrivia(s, ref pos);
                if (pos >= s.Length || s[pos] != ':')
                {
                    throw new System.FormatException("Expected ':' after object key");
                }
                pos++;
                var val = ParseValue(s, ref pos);
                obj.Set(key, val);
            }
            return obj;
        }

        private static JsonValue ParseArray(string s, ref int pos)
        {
            var arr = JsonValue.NewArray();
            pos++; // [
            while (true)
            {
                SkipTrivia(s, ref pos);
                if (pos >= s.Length) throw new System.FormatException("Unexpected end of JSON array");
                if (s[pos] == ']') { pos++; break; }
                if (s[pos] == ',') { pos++; continue; }
                arr.ArrayItems.Add(ParseValue(s, ref pos));
            }
            return arr;
        }

        private static string ParseString(string s, ref int pos)
        {
            var sb = new StringBuilder();
            pos++; // opening quote
            var closed = false;
            while (pos < s.Length)
            {
                char c = s[pos++];
                if (c == '"') { closed = true; break; }
                if (c == '\\' && pos < s.Length)
                {
                    char e = s[pos++];
                    switch (e)
                    {
                        case 'n': sb.Append('\n'); break;
                        case 'r': sb.Append('\r'); break;
                        case 't': sb.Append('\t'); break;
                        case 'b': sb.Append('\b'); break;
                        case 'f': sb.Append('\f'); break;
                        case 'u':
                            if (pos + 4 <= s.Length)
                            {
                                sb.Append((char)int.Parse(s.Substring(pos, 4), NumberStyles.HexNumber));
                                pos += 4;
                            }
                            break;
                        default: sb.Append(e); break;
                    }
                }
                else sb.Append(c);
            }
            if (!closed) throw new System.FormatException("Unterminated JSON string");
            return sb.ToString();
        }

        private static double ParseNumber(string s, ref int pos)
        {
            int start = pos;
            while (pos < s.Length && "-+0123456789.eE".IndexOf(s[pos]) >= 0) pos++;
            double v;
            if (pos == start ||
                !double.TryParse(s.Substring(start, pos - start), NumberStyles.Float,
                    CultureInfo.InvariantCulture, out v))
            {
                throw new System.FormatException("Invalid JSON value");
            }
            return v;
        }
    }
}
