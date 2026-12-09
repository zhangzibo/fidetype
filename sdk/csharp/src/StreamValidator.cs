using System;
using System.Runtime.InteropServices;
using System.Text;
using Microsoft.Win32.SafeHandles;

namespace Fidetype
{
    public enum StreamEventKind
    {
        Header = 0, Frame = 1, Hypothesis = 2, SegmentEnd = 3, End = 4, Ignored = 5, Other = 6
    }

    public enum NativeStatus
    {
        Ok = 0, NullPointer = 1, InvalidUtf8 = 2, Invalid = 3, Panic = 4
    }

    public sealed class ValidatorException : Exception
    {
        public NativeStatus Status { get; private set; }

        internal ValidatorException(NativeStatus status, string message) : base(message)
        {
            Status = status;
        }
    }

    public sealed class StreamEvent
    {
        public StreamEventKind Kind { get; private set; }
        public ulong VocabularySize { get; private set; }
        public double Time { get; private set; }
        public bool IsFinal { get; private set; }
        // Owned by this event. Non-frame events have no row.
        public double[] LogProbabilities { get; private set; }

        internal StreamEvent(StreamEventKind kind, ulong vocab, double time, bool final, double[] row)
        {
            Kind = kind;
            VocabularySize = vocab;
            Time = time;
            IsFinal = final;
            LogProbabilities = row;
        }
    }

    /// <summary>Validates successive NTS JSON records from one stream, in producer order.</summary>
    public sealed class StreamValidator : IDisposable
    {
        private readonly object sync = new object();
        private readonly ValidatorHandle handle;

        public StreamValidator()
        {
            NativeText.Check(Native.ft_validator_new(out handle));
        }

        public StreamEvent Push(string json)
        {
            lock (sync)
            {
                if (handle.IsClosed) throw new ObjectDisposedException("StreamValidator");
                byte[] line = NativeText.EncodeLine(json);
                NativeEvent result;
                NativeText.Check(Native.ft_validator_push(handle, line, out result));
                double[] row = null;
                if (result.Kind == StreamEventKind.Frame)
                {
                    UIntPtr length;
                    IntPtr values = Native.ft_validator_last_row(handle, out length);
                    if (length != result.RowLength || (length != UIntPtr.Zero && values == IntPtr.Zero))
                        throw new InvalidOperationException("The native frame and its stored row disagree.");
                    row = new double[checked((int)length.ToUInt64())];
                    if (row.Length != 0) Marshal.Copy(values, row, 0, row.Length);
                    GC.KeepAlive(handle);
                }
                return new StreamEvent(result.Kind, result.VocabularySize.ToUInt64(), result.Time,
                                       result.IsFinal != 0, row);
            }
        }

        public void Dispose()
        {
            lock (sync) handle.Dispose();
        }

        [StructLayout(LayoutKind.Sequential)]
        private struct NativeEvent
        {
            internal StreamEventKind Kind;
            internal UIntPtr VocabularySize;
            internal double Time;
            internal UIntPtr RowLength;
            internal byte IsFinal;
        }

        private sealed class ValidatorHandle : SafeHandleZeroOrMinusOneIsInvalid
        {
            public ValidatorHandle() : base(true) { }

            protected override bool ReleaseHandle()
            {
                Native.ft_validator_free(handle);
                return true;
            }
        }

        private static class Native
        {
            private const string Library = "fidetype_c";

            [DllImport(Library, CallingConvention = CallingConvention.Cdecl, ExactSpelling = true)]
            internal static extern NativeStatus ft_validator_new(out ValidatorHandle validator);

            [DllImport(Library, CallingConvention = CallingConvention.Cdecl, ExactSpelling = true)]
            internal static extern void ft_validator_free(IntPtr validator);

            [DllImport(Library, CallingConvention = CallingConvention.Cdecl, ExactSpelling = true)]
            internal static extern NativeStatus ft_validator_push(ValidatorHandle validator, [In] byte[] json,
                                                                  out NativeEvent result);

            [DllImport(Library, CallingConvention = CallingConvention.Cdecl, ExactSpelling = true)]
            internal static extern IntPtr ft_validator_last_row(ValidatorHandle validator, out UIntPtr length);

        }
    }

    internal static class NativeText
    {
        private static readonly Encoding Utf8 = new UTF8Encoding(false, true);

        internal static byte[] EncodeLine(string json)
        {
            if (json == null) throw new ArgumentNullException("json");
            if (json.IndexOf('\0') >= 0)
                throw new ArgumentException("A JSON line cannot contain a literal NUL.", "json");
            byte[] line = new byte[checked(Utf8.GetByteCount(json) + 1)];
            Utf8.GetBytes(json, 0, json.Length, line, 0);
            return line;
        }

        internal static string Copy(IntPtr value)
        {
            if (value == IntPtr.Zero) return null;
            int length = 0;
            while (Marshal.ReadByte(value, length) != 0) length = checked(length + 1);
            byte[] bytes = new byte[length];
            Marshal.Copy(value, bytes, 0, length);
            return Utf8.GetString(bytes);
        }

        internal static void Check(NativeStatus status)
        {
            if (status == NativeStatus.Ok) return;
            throw new ValidatorException(status, Copy(ft_last_error()) ?? status.ToString());
        }

        [DllImport("fidetype_c", CallingConvention = CallingConvention.Cdecl, ExactSpelling = true)]
        private static extern IntPtr ft_last_error();
    }
}
