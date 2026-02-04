import { useEffect, useRef, useCallback } from 'react';
import { useSailStore } from '../stores/sailStore';
import type { WSMessage, SailMeshResponse, ValidationReport, SCIRAConstants, RigMarkers } from '../types';

const WS_URL = 'ws://127.0.0.1:8765/ws';
const RECONNECT_DELAY = 2000;
const DEBOUNCE_DELAY = 100;

export function useWebSocket() {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const debounceTimeoutRef = useRef<NodeJS.Timeout | null>(null);

  const {
    setMainsailMesh,
    setJibMesh,
    setRigMarkers,
    setMainsailValidation,
    setJibValidation,
    setSciraConstants,
    setConnected,
    setError,
    setLoading,
  } = useSailStore();

  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      return;
    }

    const ws = new WebSocket(WS_URL);

    ws.onopen = () => {
      console.log('WebSocket connected');
      setConnected(true);
      setError(null);

      // Request SCIRA constants on connect
      ws.send(JSON.stringify({ type: 'get_constants' }));

      // Request both sails on connect to show them simultaneously
      const { mainsail, jib, twistDistribution } = useSailStore.getState();
      ws.send(JSON.stringify({
        type: 'update_mainsail',
        params: { ...mainsail, twist_distribution: twistDistribution }
      }));
      ws.send(JSON.stringify({
        type: 'update_jib',
        params: { ...jib, twist_distribution: twistDistribution }
      }));
    };

    ws.onclose = () => {
      console.log('WebSocket disconnected');
      setConnected(false);

      // Attempt to reconnect
      reconnectTimeoutRef.current = setTimeout(() => {
        connect();
      }, RECONNECT_DELAY);
    };

    ws.onerror = (event) => {
      console.error('WebSocket error:', event);
      setError('Connection error. Is the backend running?');
    };

    ws.onmessage = (event) => {
      try {
        const message: WSMessage = JSON.parse(event.data);
        handleMessage(message);
      } catch (err) {
        console.error('Failed to parse message:', err);
      }
    };

    wsRef.current = ws;
  }, [setConnected, setError]);

  const handleMessage = useCallback((message: WSMessage) => {
    setLoading(false);

    switch (message.type) {
      case 'mesh_update':
        if (message.sail === 'mainsail') {
          setMainsailMesh(message.data as SailMeshResponse);
        } else if (message.sail === 'jib') {
          setJibMesh(message.data as SailMeshResponse);
        }
        break;

      case 'rig_update':
        const rigData = message.data as {
          mainsail: SailMeshResponse;
          jib: SailMeshResponse;
          markers?: RigMarkers;
        };
        setMainsailMesh(rigData.mainsail);
        setJibMesh(rigData.jib);
        if (rigData.markers) {
          setRigMarkers(rigData.markers);
        }
        break;

      case 'validation':
        const validation = message.data as ValidationReport;
        if (message.sail === 'mainsail') {
          setMainsailValidation(validation);
        } else if (message.sail === 'jib') {
          setJibValidation(validation);
        }
        break;

      case 'validation_combined':
        const combined = message.data as {
          mainsail: ValidationReport;
          jib: ValidationReport;
        };
        if (combined.mainsail) setMainsailValidation(combined.mainsail);
        if (combined.jib) setJibValidation(combined.jib);
        break;

      case 'constants':
        setSciraConstants(message.data as SCIRAConstants);
        break;

      case 'error':
        setError(message.message || 'Unknown error');
        break;

      case 'pong':
        // Heartbeat response
        break;

      default:
        console.log('Unknown message type:', message.type);
    }
  }, [setMainsailMesh, setJibMesh, setRigMarkers, setMainsailValidation, setJibValidation, setSciraConstants, setError, setLoading]);

  const send = useCallback((message: WSMessage) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(message));
    } else {
      console.warn('WebSocket not connected');
    }
  }, []);

  const sendDebounced = useCallback((message: WSMessage) => {
    if (debounceTimeoutRef.current) {
      clearTimeout(debounceTimeoutRef.current);
    }

    debounceTimeoutRef.current = setTimeout(() => {
      setLoading(true);
      send(message);
    }, DEBOUNCE_DELAY);
  }, [send, setLoading]);

  const updateMainsail = useCallback((params: Record<string, unknown>) => {
    // Include sheet_angle from store for export consistency
    const { mainsailSheetAngle } = useSailStore.getState();
    sendDebounced({
      type: 'update_mainsail',
      params: { ...params, sheet_angle: mainsailSheetAngle },
    });
  }, [sendDebounced]);

  const updateJib = useCallback((params: Record<string, unknown>) => {
    // Include sheet_angle from store for export consistency
    const { jibSheetAngle } = useSailStore.getState();
    sendDebounced({
      type: 'update_jib',
      params: { ...params, sheet_angle: jibSheetAngle },
    });
  }, [sendDebounced]);

  // Update trim: send immediately (not debounced) to ensure it's saved
  const updateMainsailTrim = useCallback((sheetAngle: number) => {
    const { mainsail, twistDistribution } = useSailStore.getState();
    console.log('[WS] Sending mainsail trim:', sheetAngle);
    send({
      type: 'update_mainsail',
      params: { ...mainsail, twist_distribution: twistDistribution, sheet_angle: sheetAngle },
    });
  }, [send]);

  const updateJibTrim = useCallback((sheetAngle: number) => {
    const { jib, twistDistribution } = useSailStore.getState();
    console.log('[WS] Sending jib trim:', sheetAngle);
    send({
      type: 'update_jib',
      params: { ...jib, twist_distribution: twistDistribution, sheet_angle: sheetAngle },
    });
  }, [send]);

  const updateRig = useCallback((params: Record<string, unknown>) => {
    sendDebounced({
      type: 'update_rig',
      params,
    });
  }, [sendDebounced]);

  useEffect(() => {
    connect();

    return () => {
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
      }
      if (debounceTimeoutRef.current) {
        clearTimeout(debounceTimeoutRef.current);
      }
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, [connect]);

  return {
    send,
    updateMainsail,
    updateJib,
    updateRig,
    updateMainsailTrim,
    updateJibTrim,
    isConnected: useSailStore((state) => state.isConnected),
  };
}
