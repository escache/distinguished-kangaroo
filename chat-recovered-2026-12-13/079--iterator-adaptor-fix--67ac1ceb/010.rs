// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Iterator adaptor fix
// Conversation ID: 67ac1ceb-fa74-8004-afbe-635c112f7659
// Created: 2025-02-12T04:00:44.246508+00:00  Concepts: Kangaroo/BSGS/Pollard
// Export path: scripts/1917--iterator-adaptor-fix--67ac1ceb-fa74-8004-afbe-635c112f7659/027.rs  SHA256: f978ec4077718f2129be437e7aa4b969c80387ff1088ab5df71ab87d48317c8a
// These macros are exported for use throughout your crate.
#[macro_export]
macro_rules! impl_serializable {
    ($thing:ident, $($field:ident),+) => {
        impl Serializable for $thing {
            // Serializes each field and concatenates the resulting bytes.
            fn serialize(&self) -> Vec<u8> {
                let mut ret = Vec::new();
                $(
                    // Each field must implement Serializable.
                    ret.extend(self.$field.serialize().into_iter());
                )+
                ret
            }

            // Constructs a SerializeIter to allow iterative serialization.
            fn serialize_iter<'a>(&'a self) -> SerializeIter<'a> {
                SerializeIter {
                    data_iter: None,
                    // Creates a boxed iterator over references to each field cast as &dyn Serializable.
                    sub_iter_iter: Box::new(vec![
                        $( &self.$field as &dyn Serializable, )+
                    ].into_iter()),
                    sub_iter: None,
                    sub_started: false,
                }
            }

            // Deserializes each field in order and builds an instance of the type.
            fn deserialize<I: Iterator<Item = u8>>(mut iter: I) -> Result<$thing> {
                use crate::util::misc::prepend_err;
                Ok($thing {
                    $(
                        $field: prepend_err(stringify!($field), Serializable::deserialize(iter.by_ref()))?,
                    )+
                })
            }
        }
    };
}

#[macro_export]
macro_rules! impl_serializable_newtype {
    ($thing:ident, $parent:ty) => {
        impl Serializable for $thing {
            // For newtypes, pattern match on the inner data and call its serialize.
            fn serialize(&self) -> Vec<u8> {
                // Note: this pattern assumes $thing is defined as a tuple struct.
                let &$thing(ref data) = self;
                data.serialize()
            }

            // Deserializes the inner type and wraps it in the newtype.
            fn deserialize<I: Iterator<Item = u8>>(iter: I) -> ::std::io::Result<$thing> {
                let raw = Serializable::deserialize(iter);
                raw.map(|ok| $thing(ok))
            }
        }
    };
}

#[macro_export]
macro_rules! impl_message {
    ($thing:ident, $name:expr) => {
        impl $thing {
            /// Returns a human-readable description of the message.
            fn command() -> String {
                $name.to_string()
            }
        }

        // Implements the Message trait, requiring a command method.
        impl Message for $thing {
            fn command(&self) -> String {
                $thing::command()
            }
        }
    };
}
