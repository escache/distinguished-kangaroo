// Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
// Conversation: Unusual Character Query
// Conversation ID: 67ab58c6-084c-8004-b121-0c63707f8f81
// Created: 2025-02-11T14:03:50.757036+00:00  Concepts: Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
// Export path: scripts/1914--unusual-character-query--67ab58c6-084c-8004-b121-0c63707f8f81/009.rs  SHA256: 4a3ec382cd66486dcb66719d9350061ce8ca1d18646593b92bae5b899fcd5afe
// Rust Bitcoin Library
// Written in 2014 by
//   Andrew Poelstra <apoelstra@wpsoftware.net>
//
// To the extent possible under law, the author(s) have dedicated all
// copyright and related and neighboring rights to this software to
// the public domain worldwide. This software is distributed without
// any warranty.
//
// You should have received a copy of the CC0 Public Domain Dedication
// along with this software.
// If not, see <http://creativecommons.org/publicdomain/zero/1.0/>.

#![doc(
    html_logo_url = "https://www.wpsoftware.net/rustdoc/logo.png",
    html_favicon_url = "https://www.wpsoftware.net/rustdoc/favicon.ico"
)]
//! # Sockets
//!
//! This module provides support for low-level network communication.

use std::io::{self, Error, ErrorKind, Result, Write};
use std::net::{TcpStream, ToSocketAddrs};
use std::time::Duration;
use std::thread;

use rand::thread_rng;
use rand::Rng;

use network::constants;
use network::address::Address;
use network::serialize::{CheckedData, CommandString, Message, Serializable};
use network::message_network::VersionMessage;
use util::misc::prepend_err;

/// Container for a network message with its command extracted.
pub struct MessageData {
    /// Raw message payload.
    pub data: Vec<u8>,
    /// The command string from the network header.
    pub command: String,
}

/// Format an IP address to a 16-byte array as required by the Bitcoin protocol.
fn ipaddr_to_bitcoin_addr(ipaddr: &std::net::IpAddr) -> [u8; 16] {
    match *ipaddr {
        std::net::IpAddr::V4(addr) => {
            let octets = addr.octets();
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0xff, 0xff, octets[0], octets[1], octets[2], octets[3]]
        }
        std::net::IpAddr::V6(addr) => addr.octets(),
    }
}

/// A network socket along with information about the peer.
#[derive(Clone)]
pub struct Socket {
    /// The underlying TCP stream.
    stream: Option<TcpStream>,
    /// Services supported by us.
    pub services: u64,
    /// Our user agent.
    pub user_agent: String,
    /// Nonce to identify our version messages.
    pub version_nonce: u64,
    /// Network magic.
    pub magic: u32,
}

impl Socket {
    /// Construct a new socket with the given network magic.
    pub fn new(magic: u32) -> Socket {
        let mut rng = thread_rng();
        Socket {
            stream: None,
            services: 0,
            version_nonce: rng.gen(),
            user_agent: constants::USER_AGENT.to_string(),
            magic,
        }
    }

    /// Connect to the peer at the specified host and port.
    pub fn connect<A: ToSocketAddrs>(&mut self, addr: A) -> Result<()> {
        let stream = TcpStream::connect(addr)?;
        stream.set_read_timeout(Some(Duration::from_secs(10)))?;
        stream.set_write_timeout(Some(Duration::from_secs(10)))?;
        self.stream = Some(stream);
        Ok(())
    }

    /// Return the network address of the peer.
    pub fn receiver_address(&self) -> Result<Address> {
        if let Some(ref s) = self.stream {
            let peer_addr = s.peer_addr()?;
            Ok(Address {
                services: self.services,
                address: ipaddr_to_bitcoin_addr(&peer_addr.ip()),
                port: peer_addr.port(),
            })
        } else {
            Err(io::Error::new(ErrorKind::NotConnected, "No connection"))
        }
    }

    /// Return our local network address.
    pub fn sender_address(&self) -> Result<Address> {
        if let Some(ref s) = self.stream {
            let local_addr = s.local_addr()?;
            Ok(Address {
                services: self.services,
                address: ipaddr_to_bitcoin_addr(&local_addr.ip()),
                port: local_addr.port(),
            })
        } else {
            Err(io::Error::new(ErrorKind::NotConnected, "No connection"))
        }
    }

    /// Produce a version message appropriate for this socket.
    pub fn version_message(&mut self, start_height: i32) -> Result<VersionMessage> {
        let timestamp = now().to_timespec().sec;
        let recv_addr = self.receiver_address()?;
        let send_addr = self.sender_address()?;
        Ok(VersionMessage {
            version: constants::PROTOCOL_VERSION,
            services: constants::SERVICES,
            timestamp,
            receiver: recv_addr,
            sender: send_addr,
            nonce: self.version_nonce,
            user_agent: self.user_agent.clone(),
            start_height,
            relay: false,
        })
    }

    /// Send a message over the socket.
    pub fn send_message(&mut self, message: &Message) -> Result<()> {
        if self.stream.is_none() {
            return Err(io::Error::new(ErrorKind::NotConnected, "Not connected"));
        }
        let payload = message.serialize();
        let mut wire_message = self.magic.serialize();
        wire_message.extend(CommandString(message.command()).serialize().into_iter());
        wire_message.extend(CheckedData(payload).serialize().into_iter());
        self.stream.as_mut().unwrap().write_all(&wire_message)
    }

    /// Receive the next message from the peer, verifying the header.
    pub fn receive_message(&mut self) -> Result<MessageData> {
        if let Some(ref mut s) = self.stream {
            let mut bytes = s.bytes().filter_map(|r| r.ok());
            let magic: u32 = Serializable::deserialize(&mut bytes)?;
            if magic != self.magic {
                return Err(io::Error::new(
                    ErrorKind::Other,
                    format!("bad magic: {:x} did not match network magic {:x}", magic, self.magic),
                ));
            }
            let CommandString(command) = Serializable::deserialize(&mut bytes)?;
            let CheckedData(payload) = Serializable::deserialize(&mut bytes)?;
            Ok(MessageData { command, data: payload })
        } else {
            Err(io::Error::new(ErrorKind::NotConnected, "Not connected"))
        }
    }
}
