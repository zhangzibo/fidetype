using System;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;

namespace Fidetype
{
    public enum DecisionKind
    {
        Commit = 0, Offer = 1, Ask = 2, Abstain = 3, OfferWords = 4,
        Preview = 5, Invalid = 6, Unknown = 7
    }

    public sealed class TrackedDecision
    {
        public readonly DecisionKind Kind;
        public readonly string Profile;
        // Null unless the native tracker allows forwarding a text commit.
        public readonly string ForwardableText;
        public readonly string[] Offered;
        public readonly string[] Errors;
        public readonly string[] Warnings;

        internal TrackedDecision(DecisionKind kind, string profile, string text, string[] offered,
                                 string[] errors, string[] warnings)
        {
            Kind = kind;
            Profile = profile;
            ForwardableText = text;
            Offered = offered;
            Errors = errors;
            Warnings = warnings;
        }
    }

    /// <summary>Handle ordered trust decisions for one consumer stream.</summary>
    public sealed class DecisionTracker : IDisposable
    {
        private readonly object sync = new object();
        private readonly TrackerHandle handle;
        private const string Library = "fidetype_c";

        public DecisionTracker()
        {
            NativeText.Check(ft_tracker_new(out handle));
        }

        public TrackedDecision Push(string json)
        {
            lock (sync)
            {
                if (handle.IsClosed) throw new ObjectDisposedException("DecisionTracker");
                NativeDecision value;
                var status = ft_tracker_push(handle, NativeText.EncodeLine(json), out value);
                try
                {
                    NativeText.Check(status);
                    string profile = NativeText.Copy(value.Profile);
                    string text = value.Forward != 0 && value.Kind == DecisionKind.Commit && profile == "text"
                        ? NativeText.Copy(value.Committed) : null;
                    return new TrackedDecision(value.Kind, profile, text, CopyList(value.Offered, value.OfferCount),
                        CopyList(value.Errors, value.ErrorCount), CopyList(value.Warnings, value.WarningCount));
                }
                finally { ft_handled_decision_free(ref value); }
            }
        }

        public void Dispose()
        {
            lock (sync) handle.Dispose();
        }

        private static string[] CopyList(IntPtr values, UIntPtr count)
        {
            var result = new string[checked((int)count.ToUInt64())];
            for (int i = 0; i < result.Length; i++)
                result[i] = NativeText.Copy(Marshal.ReadIntPtr(values, checked(i * IntPtr.Size)));
            return result;
        }

        [StructLayout(LayoutKind.Sequential)]
        private struct NativeDecision
        {
            internal DecisionKind Kind;
            internal byte Forward;
            internal IntPtr Profile, Committed;
            internal byte HasTick;
            internal double Tick;
            internal IntPtr Offered;
            internal UIntPtr OfferCount;
            internal IntPtr Errors;
            internal UIntPtr ErrorCount;
            internal IntPtr Warnings;
            internal UIntPtr WarningCount;
        }

        private sealed class TrackerHandle : SafeHandleZeroOrMinusOneIsInvalid
        {
            public TrackerHandle() : base(true) { }
            protected override bool ReleaseHandle()
            {
                ft_tracker_free(handle);
                return true;
            }
        }

        [DllImport(Library, CallingConvention = CallingConvention.Cdecl, ExactSpelling = true)]
        private static extern NativeStatus ft_tracker_new(out TrackerHandle tracker);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl, ExactSpelling = true)]
        private static extern NativeStatus ft_tracker_push(TrackerHandle tracker, [In] byte[] json, out NativeDecision value);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl, ExactSpelling = true)]
        private static extern void ft_handled_decision_free(ref NativeDecision value);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl, ExactSpelling = true)]
        private static extern void ft_tracker_free(IntPtr tracker);
    }
}
